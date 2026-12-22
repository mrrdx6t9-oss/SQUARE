const fs=require('node:fs');const path=require('node:path');
const root=path.resolve(__dirname,'..');
const vendor=path.join(root,'web/vendor');fs.mkdirSync(vendor,{recursive:true});
fs.copyFileSync(path.join(root,'node_modules/@supabase/supabase-js/dist/umd/supabase.js'),path.join(vendor,'supabase.js'));
const vision=path.join(root,'web/vision');
fs.mkdirSync(vision,{recursive:true});
fs.copyFileSync(path.join(root,'node_modules/@mediapipe/tasks-vision/vision_bundle.mjs'),path.join(vision,'vision_bundle.mjs'));
fs.cpSync(path.join(root,'node_modules/@mediapipe/tasks-vision/wasm'),path.join(vision,'wasm'),{recursive:true});
console.log('Assets ready.');
