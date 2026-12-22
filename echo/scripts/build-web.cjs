// Web preview: local MediaPipe expression sampling, without native host or ONNX.
const fs=require('node:fs'),path=require('node:path');
const root=path.resolve(__dirname,'..'),src=path.join(root,'web'),out=path.join(root,'dist');
fs.rmSync(out,{recursive:true,force:true});fs.mkdirSync(out,{recursive:true});
for(const file of ['index.html','landing.css','launch-theme.js','echo.html','account.js','access.js','access.css','config.js','chat.css','mode-state.js','mood-state.js','mood-ui.js','face-cue.js','dashboard.css','dashboard.js','camera.js','chat-history.js','chat.js','workspace.js','ears.js','web-ears.js','boy.webp','girl.webp']){
 fs.copyFileSync(path.join(src,file),path.join(out,file));
}
fs.cpSync(path.join(src,'art'),path.join(out,'art'),{recursive:true});
const installed=path.join(root,'node_modules/@supabase/supabase-js/dist/umd/supabase.js');
const prepared=path.join(src,'vendor/supabase.js');
const sdk=fs.existsSync(installed)?installed:prepared;
if(!fs.existsSync(sdk))throw Error('Install the locked dependencies first: npm ci --omit=dev');
fs.mkdirSync(path.join(out,'vendor'),{recursive:true});fs.copyFileSync(sdk,path.join(out,'vendor/supabase.js'));
const vision=path.join(root,'node_modules/@mediapipe/tasks-vision');
const preparedVision=path.join(src,'vision');
const runtime=fs.existsSync(path.join(vision,'vision_bundle.mjs'))?vision:preparedVision;
if(!fs.existsSync(path.join(runtime,'vision_bundle.mjs'))||!fs.existsSync(path.join(runtime,'wasm')))throw Error('Install locked MediaPipe dependencies: npm ci --omit=dev');
fs.mkdirSync(path.join(out,'vision'),{recursive:true});
fs.copyFileSync(path.join(runtime,'vision_bundle.mjs'),path.join(out,'vision','vision_bundle.mjs'));
fs.cpSync(path.join(runtime,'wasm'),path.join(out,'vision','wasm'),{recursive:true});
fs.copyFileSync(path.join(preparedVision,'face_landmarker.task'),path.join(out,'vision','face_landmarker.task'));
console.log('Web preview ready in dist/. Native-only files excluded.');
// Fail the build if the native live diagnostic leaks into the static output.
for (const entry of fs.readdirSync(out,{recursive:true})) {
  if (/live-expression|live-preload|\.onnx$|\.py$/i.test(entry) ||
      (/\.(html|js)$/.test(entry) && /eyes-live|live-label/.test(fs.readFileSync(path.join(out,entry),'utf8')))) {
    throw new Error('Native expression diagnostics cannot ship in the web preview.');
  }
}
