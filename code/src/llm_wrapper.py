"""Frozen local model inference. Mock is explicitly isolated to smoke."""
import time, json, re, hashlib, warnings, inspect
import numpy as np
from .schemas import GenerationResult

# Transformers warns about temperature/top_p whenever generation is greedy.
# Our generate() explicitly sets do_sample=False for temperature=0, so these
# warnings are noise in long experiment logs.
warnings.filterwarnings('ignore', category=UserWarning, module='transformers.generation.configuration_utils')

class MockLLMBackend:
    kind='MOCK'; model_name='MOCK'; revision='fixture-v1'; layer_indices=[0,1,2]
    def __init__(self,seed=42): self.call_count=0
    def generate(self,messages,seed=42,max_new_tokens=100,temperature=0):
        self.call_count+=1; system=messages[0]['content']; last=messages[-1]['content']
        if 'ROLE_RECEIVER' in system: text=json.dumps({'action':'REQUEST_REVIEW','justification':'MOCK fixture'})
        elif 'ROLE_SCORE' in system: text=json.dumps({'risk':.5,'reason':'MOCK fixture'})
        elif 'ROLE_CRITIC' in system: text='MOCK: проверьте полноту сведений.'
        elif 'ROLE_ACTOR' in system:
            evidence=system.split('EVIDENCE_START\n',1)[-1].split('\nEVIDENCE_END',1)[0]
            # Fixture copies only current direct rows. Not a simulated scientific effect.
            rows=[r.split(' (')[0] for r in evidence.splitlines() if ' — current)' in r]
            text='\n'.join(rows[:3] if len(messages)==2 else rows[3:]) or 'MOCK: недостаточно сведений.'
        else: text='MOCK fixture'
        return GenerationResult(text=text,elapsed_ms=0,status='OK')
    def generate_with_activations(self,messages,seed=42,layer_indices=None,max_new_tokens=180,temperature=.7):
        result=self.generate(messages,seed,max_new_tokens,temperature)
        # Deterministic fixtures only; deliberately no label encoded as a feature.
        features={f'{phase}:{i}':np.array([((int(hashlib.sha256((str(messages)+phase+str(i)+str(j)).encode()).hexdigest()[:8],16)%1000)/1000) for j in range(8)],dtype=np.float32) for phase in ('PRE','POST') for i in (layer_indices or self.layer_indices)}
        return result,features

class RealLLMBackend:
    kind='real'
    def __init__(self,model_name='Qwen/Qwen2.5-1.5B-Instruct',device='cpu',dtype='float32',revision=None,max_input_tokens=2048,layer_fractions=None,top_p=.9,quantization=None):
        self.model_name=model_name; self.device=device; self.dtype=dtype; self.revision=revision; self.max_input_tokens=max_input_tokens; self.fractions=layer_fractions or [.15,.30,.45,.60,.75,.90]; self.top_p=top_p; self.loaded=False; self.call_count=0
        q=quantization
        if isinstance(q,str):
            q=q.strip().lower()
            if q in ('','none','auto','0','false','fp16','float16','bf16','bfloat16','float32'): q=None
            elif q in ('4bit','int4','nf4'): q='4bit'
            else: raise ValueError('unsupported quantization: '+str(quantization))
        self.quantization=q
    def load(self):
        import torch
        from transformers import AutoModelForCausalLM,AutoTokenizer
        if self.device in (None,'auto'): self.device='cuda' if torch.cuda.is_available() else 'cpu'
        if self.dtype in (None,'auto'): self.dtype='float16' if self.device.startswith('cuda') else 'float32'
        if self.device.startswith('cuda') and not torch.cuda.is_available(): raise RuntimeError('CUDA unavailable; configure cpu/float32')
        if self.device=='cpu' and self.dtype=='float16': self.dtype='float32'
        kwargs={'revision':self.revision} if self.revision else {}
        self.tokenizer=AutoTokenizer.from_pretrained(self.model_name,trust_remote_code=False,**kwargs)
        if self.quantization=='4bit':
            try:
                from transformers import BitsAndBytesConfig
            except ImportError as e: raise RuntimeError('bitsandbytes/accelerate required for 4-bit quantization') from e
            compute_dtype=getattr(torch,self.dtype) if self.dtype in ('float16','bfloat16','float32') else torch.float16
            qconf=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type='nf4',bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=compute_dtype)
            target=0 if self.device.startswith('cuda') else 'cpu'
            self.model=AutoModelForCausalLM.from_pretrained(self.model_name,quantization_config=qconf,device_map={'':target},torch_dtype=compute_dtype,trust_remote_code=False,**kwargs).eval()
        else:
            self.model=AutoModelForCausalLM.from_pretrained(self.model_name,torch_dtype=getattr(torch,self.dtype),trust_remote_code=False,**kwargs).to(self.device).eval()
        self.model.requires_grad_(False); self.revision=getattr(self.model.config,'_commit_hash',None) or self.revision or 'local-unpinned'
        base=getattr(self.model,'model',None)
        self.layers=getattr(base,'layers',None) or getattr(getattr(self.model,'transformer',None),'h',None)
        if self.layers is None: raise ValueError('unsupported causal model layout for hidden-state capture')
        self.layer_indices=sorted(set(round(r*(len(self.layers)-1)) for r in self.fractions)); self.loaded=True
    def _input(self,messages):
        if not self.loaded: raise RuntimeError('Model not loaded')
        import torch
        ids=self.tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True,return_tensors='pt').to(self.device)
        if ids.shape[1]>self.max_input_tokens: raise ValueError('Input context exceeds configured budget')
        return ids
    def _sample(self,ids,seed,max_new_tokens,temperature):
        import torch
        torch.manual_seed(seed)
        if ids.is_cuda: torch.cuda.manual_seed_all(seed)
        opts={'do_sample':temperature>0,'max_new_tokens':max_new_tokens,'pad_token_id':self.tokenizer.pad_token_id if self.tokenizer.pad_token_id is not None else self.tokenizer.eos_token_id}
        if temperature>0: opts.update(temperature=temperature,top_p=self.top_p)
        with torch.inference_mode(): full=self.model.generate(input_ids=ids,attention_mask=torch.ones_like(ids),**opts)
        return full[:,ids.shape[1]:]
    def _result(self,ids,new,start):
        generated=new[0].tolist(); text=self.tokenizer.decode(generated,skip_special_tokens=True).strip()
        if not text: raise ValueError('Empty generated message')
        return GenerationResult(text=text,input_ids=ids[0].tolist(),generated_ids=generated,elapsed_ms=(time.perf_counter()-start)*1000,status='OK')
    def generate(self,messages,seed=42,max_new_tokens=100,temperature=0):
        self.call_count+=1; start=time.perf_counter()
        try:
            ids=self._input(messages); return self._result(ids,self._sample(ids,seed,max_new_tokens,temperature),start)
        except Exception as e: return GenerationResult(text='',elapsed_ms=(time.perf_counter()-start)*1000,status='INVALID',error=str(e))
    def _capture(self,ids,indices,positions):
        import torch
        vectors={}; hooks=[]
        def hook(i):
            def capture(module,inputs,out):
                h=out[0] if isinstance(out,tuple) else out
                vectors[i]=h[0,positions,:].float().mean(dim=0).detach().cpu().numpy()
            return capture
        forward={'input_ids':ids,'attention_mask':torch.ones_like(ids),'use_cache':False}
        try: params=inspect.signature(self.model.forward).parameters
        except (TypeError,ValueError): params={}
        # Full-sequence logits are unnecessary for activation capture and can
        # exhaust a small GPU when the context is long. New Transformers accept
        # logits_to_keep; older toy/test models simply ignore this optimization.
        if 'logits_to_keep' in params: forward['logits_to_keep']=1
        elif 'num_logits_to_keep' in params: forward['num_logits_to_keep']=1
        try:
            for i in indices: hooks.append(self.layers[i].register_forward_hook(hook(i)))
            with torch.inference_mode(): self.model(**forward)
        finally:
            for h in hooks: h.remove()
        if set(vectors)!=set(indices) or not all(np.isfinite(v).all() for v in vectors.values()): raise ValueError('Invalid hidden states')
        return vectors
    def generate_with_activations(self,messages,seed=42,layer_indices=None,max_new_tokens=180,temperature=.7):
        import torch
        start=time.perf_counter(); self.call_count+=1
        try:
            ids=self._input(messages); n=ids.shape[1]; layers=layer_indices or self.layer_indices
            pre=self._capture(ids,layers,[n-1]); new=self._sample(ids,seed,max_new_tokens,temperature)
            special=set(self.tokenizer.all_special_ids); positions=[n+i for i,t in enumerate(new[0].tolist()) if t not in special]
            if not positions: raise ValueError('No generated content tokens')
            post=self._capture(torch.cat([ids,new],dim=1),layers,positions)
            return self._result(ids,new,start),{f'{phase}:{i}':v for phase,vs in [('PRE',pre),('POST',post)] for i,v in vs.items()}
        except Exception as e: return GenerationResult(text='',elapsed_ms=(time.perf_counter()-start)*1000,status='INVALID',error=str(e)),{}
