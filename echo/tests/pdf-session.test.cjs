const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const {createBrainSession}=require('../desktop/brain-session.cjs'),{readPdf,MAX_PDF_BYTES}=require('../desktop/pdf-file.cjs');
const request=text=>({text,mode:'teacher',mood:'caring'});
function fixture(t){
 const root=fs.mkdtempSync(path.join(os.tmpdir(),'square-pdf-'));
 const sessions=[];
 t.after(async()=>{
   for(const session of sessions)session.reset();
   // Stop workers before deleting the fixture on Windows.
   await fs.promises.rm(root,{recursive:true,force:true,maxRetries:12,retryDelay:100});
 });
 for(const file of ['brain/chat.py','skills/core.py','skills/clock.py','vault/onboarding.py','requirements.txt']){
   const p=path.join(root,file);fs.mkdirSync(path.dirname(p),{recursive:true});fs.writeFileSync(p,'');
 }
 for(const file of ['llm.py','modes.py','moods.py','teacher_prompts.py','pdf_teacher.py'])fs.copyFileSync(path.join(__dirname,'../../brain',file),path.join(root,'brain',file));
 fs.writeFileSync(path.join(root,'brain/providers.py'),`import time
class ProviderError(RuntimeError): pass
class InlinePDF:
 def __init__(self,data): self.data=data
def provider_status(): return {"message":"test"}
class Fake:
 def generate(self,messages,instruction,document=None):
  text=messages[-1]["text"]
  if text=="slow": time.sleep(3)
  if text=="fail": raise RuntimeError("PRIVATE_PROVIDER_ERROR")
  return (document.data[:40].decode() if document else "NO_PDF")+" | "+instruction+" | "+" | ".join(m["text"] for m in messages if m["role"]=="user")
def create_provider(): return Fake()
`);
 return {root, createSession(options){const session=createBrainSession(options);sessions.push(session);return session;}};
}
test('native file reader verifies signature, extension and bounded size, exposes only basename',t=>{
 const {root,createSession}=fixture(t),pdf=path.join(root,'lecture.pdf'),fake=path.join(root,'fake.pdf'),notpdf=path.join(root,'lecture.txt'),large=path.join(root,'large.pdf');
 fs.writeFileSync(pdf,'%PDF-1.4\nmarker');fs.writeFileSync(fake,'not pdf');fs.writeFileSync(notpdf,'%PDF-1.4');fs.writeFileSync(large,'%PDF-1.4');fs.truncateSync(large,MAX_PDF_BYTES+1);
 const r=readPdf(pdf);assert.equal(r.ok,true);assert.equal(r.name,'lecture.pdf');assert.equal(r.data.toString(),'%PDF-1.4\nmarker');
 for(const p of [fake,notpdf,large,root,'relative.pdf',path.join(root,'missing.pdf')])assert.equal(readPdf(p).ok,false);
});
test('actual PDF worker preserves document-only history, reuses presets and rejects ordinary or injected requests',async t=>{
 const {root,createSession}=fixture(t),pdf=createSession({pdf:true,timeoutMs:5000}),normal=createSession({timeoutMs:5000});

 assert.equal(pdf.open(root,Buffer.from('not pdf')).ok,false);
 assert.equal(normal.open(root,Buffer.from('%PDF-1.4')).ok,false);
 const ordinary=normal.open(root).id;await normal.ask(ordinary,request('NORMAL_PRIVATE'));
 const id=pdf.open(root,Buffer.from('%PDF-1.4 DOCUMENT_A')).id;
 assert.equal((await pdf.ask(id,{...request('hello'),mode:'friendly'})).ok,false);
 assert.equal((await pdf.ask(id,{...request('hello'),file:'anything'})).ok,false);
 const first=await pdf.ask(id,request('/quiz'));assert.equal(first.ok,true);assert.match(first.text,/DOCUMENT_A/);assert.match(first.text,/5 short-answer quiz/);assert.doesNotMatch(first.text,/NORMAL_PRIVATE/);
 const second=await pdf.ask(id,{...request('my answer'),mood:'sleepy'});assert.match(second.text,/5 short-answer quiz/);assert.match(second.text,/Sleepy:/);
 assert.doesNotMatch((await pdf.ask(id,request('fail'))).text,/PRIVATE_PROVIDER_ERROR/);
 assert.doesNotMatch((await normal.ask(ordinary,request('ordinary follow up'))).text,/DOCUMENT_A|my answer/);
 assert.equal(pdf.end(id),true);
 const newId=pdf.open(root,Buffer.from('%PDF-1.4 DOCUMENT_B')).id;const fresh=await pdf.ask(newId,request('/summary'));
 assert.match(fresh.text,/DOCUMENT_B/);assert.doesNotMatch(fresh.text,/DOCUMENT_A|my answer/);assert.match(fresh.text,/6-8 short bullet points/);
});
test('cancelling an in-flight PDF request clears local session; stale replies cannot reach new document',async t=>{
 const {root,createSession}=fixture(t),pdf=createSession({pdf:true,timeoutMs:5000});
 const id=pdf.open(root,Buffer.from('%PDF-1.4 DOCUMENT_A')).id;
 const pending=pdf.ask(id,request('slow'));assert.equal(pdf.end(id),true);assert.equal((await pending).reset,true);
 const newId=pdf.open(root,Buffer.from('%PDF-1.4 DOCUMENT_B')).id;
 assert.equal((await pdf.ask(id,request('old ask'))).reset,true);
 const reply=await pdf.ask(newId,request('new ask'));assert.match(reply.text,/DOCUMENT_B/);assert.doesNotMatch(reply.text,/DOCUMENT_A/);
});
