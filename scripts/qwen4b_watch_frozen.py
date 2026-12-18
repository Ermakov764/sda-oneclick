"""Resume monitoring an already launched frozen series, without duplicate inference."""
import concurrent.futures,datetime,json,time
from qwen4b_orchestrate import OUT,END,DEADLINE,ssh,write
HOSTS=['100.124.80.60','100.90.34.92','100.90.46.60','100.76.211.56']
def main():
 jobs=[(h,'main') for h in HOSTS]+[('100.90.34.92','main_extra')]
 write('controller_status.json',{'phase':'main','deadline':DEADLINE,'hosts':HOSTS,'tasks':112,'families':16,'reassigned_from_server3':True})
 while time.time()<END+30:
  states={}
  def get(job):
   h,phase=job
   try:
    r=ssh(h,f'cat ~/qwen4b-20261217/{phase}/status.json',12)
    return h+'/'+phase,json.loads(r.stdout) if r.returncode==0 else {'status':'waiting_or_unreachable'}
   except Exception as e:return h+'/'+phase,{'status':'unreachable','error':str(e)}
  with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:states=dict(pool.map(get,jobs))
  write('progress.json',states)
  if all(s.get('status') in ['complete','stopped','deadline'] for s in states.values()):break
  time.sleep(25)
 write('controller_status.json',{'phase':'collected','deadline':DEADLINE,'hosts':HOSTS,'tasks':112,'families':16,'note':'Workers stopped themselves or time budget reached; finisher collects raw data'})
if __name__=='__main__':main()
