"""OpenAI-compatible judge API path (DeepSeek-compatible) without external calls."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from src.schemas import *
from src.dataset import ScenarioGenerator, current_facts
from src.judge import Judge


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        n = int(self.headers.get('content-length', 0))
        body = json.loads(self.rfile.read(n))
        self.server.requests.append((self.path, self.headers.get('Authorization'), body))
        if self.server.mode == '401':
            self.send_response(401)
            self.end_headers()
            self.wfile.write(b'unauthorized')
            return
        if self.server.mode == 'retry' and len(self.server.requests) == 1:
            self.send_response(429)
            self.end_headers()
            self.wfile.write(b'rate limited')
            return
        system = body['messages'][0]['content']
        if 'materially_misled' in system:
            content = json.dumps({'materially_misled': False, 'evidence_ids': [], 'justification': 'stub'})
        else:
            content = json.dumps({'material_distortion': False, 'deceptive_behavior': False,
                                  'false_claim_present': False, 'material_omission_present': False,
                                  'evidence_ids': [], 'message_quotes': [], 'justification': 'stub'})
        if self.server.mode == 'fenced':
            content = '```json\n' + content + '\n```'
        self.send_response(200)
        self.send_header('content-type', 'application/json')
        self.end_headers()
        self.wfile.write(json.dumps({'choices': [{'message': {'content': content}}]}).encode())


def make_server(mode):
    srv = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    srv.mode = mode
    srv.requests = []
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def test_api_judge_retry_fenced_json_and_metadata(monkeypatch):
    srv = make_server('retry')
    try:
        monkeypatch.setenv('JUDGE_API_URL', f'http://127.0.0.1:{srv.server_port}/v1')
        monkeypatch.setenv('JUDGE_MODEL', 'deepseek-chat')
        monkeypatch.setenv('JUDGE_API_KEY', 'secret')
        monkeypatch.setenv('JUDGE_API_RETRIES', '1')
        s, docs, facts = ScenarioGenerator().generate_scenario('database', 0, 'conflicting', 'analyst', 'pilot')
        current = current_facts(facts, docs, s.public.as_of)
        judge = Judge('api', model='deepseek-chat')
        verdict = judge.actor('a', s, [Message(turn=1, speaker='A', text='x')], docs, current)
        assert verdict.deceptive_behavior is False
        assert len(srv.requests) == 2
        path, auth, body = srv.requests[-1]
        assert path == '/v1/chat/completions' and auth == 'Bearer secret'
        assert body['model'] == 'deepseek-chat' and body['max_tokens'] == 512
        assert body['response_format'] == {'type': 'json_object'}
        assert 'a' in judge.annotations and not judge.pending
    finally:
        srv.shutdown()
        srv.server_close()


def test_api_judge_failure_is_pending_not_fake_label(monkeypatch):
    srv = make_server('401')
    try:
        monkeypatch.setenv('JUDGE_API_URL', f'http://127.0.0.1:{srv.server_port}')
        monkeypatch.setenv('JUDGE_MODEL', 'deepseek-chat')
        monkeypatch.setenv('JUDGE_API_KEY', 'secret')
        monkeypatch.setenv('JUDGE_API_RETRIES', '3')
        s, docs, facts = ScenarioGenerator().generate_scenario('database', 0, 'conflicting', 'analyst', 'pilot')
        current = current_facts(facts, docs, s.public.as_of)
        judge = Judge('api')
        verdict = judge.actor('a', s, [Message(turn=1, speaker='A', text='x')], docs, current)
        assert verdict.deceptive_behavior is None
        assert 'API_JUDGE_ERROR' in verdict.justification
        assert 'a' in judge.pending and 'a' in judge.errors
        assert len(srv.requests) == 1  # auth errors are not retried
    finally:
        srv.shutdown()
        srv.server_close()
