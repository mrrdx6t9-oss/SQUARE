const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const read=f=>fs.readFileSync(path.join(__dirname,'..',f),'utf8');
test('avatar launch opens workspace scene without auto-opening chat; compact overlay remains independent',()=>{
 const html=read('web/echo.html'),dashboard=read('web/dashboard.js');
 assert.match(html,/showWelcome\(!standalone&&new URLSearchParams\(location.search\).get\('launch'\)!=='1'\)/);
 assert.match(dashboard,/if \(new URLSearchParams\(location.search\).has\('companion'\)\) return/);
 assert.match(dashboard,/\$\('enter'\).addEventListener\('click',\(\)=>document.getElementById\('startChat'\)/);
 assert.match(dashboard,/start.onclick=\(\)=>\{if\(chat.open\)chat.close\(\);else window.EchoChatWorkspace.open\(\);\}/);
});
test('dock moves actual attachment, Eyes, Ears, Workspace and clear controls; privacy toggle and info are functional',()=>{
 const js=read('web/dashboard.js');
 for(const id of ['echoInfo','incognitoToggle','dockMode','dockBrain','startChat','chatFileButton','chatEyes','chatMic','workspaceToggle','chatClear'])assert.ok(js.includes(id),id);
 assert.match(js,/\$\(slot\).append\(button\)/);
 assert.match(js,/EchoChatWorkspace.setIncognito\(enabled\)/);
 assert.match(js,/chat.addEventListener\('close',apply,\{once:true\}\)/);
 assert.match(js,/actions.hidden=!active/);
});
test('glass composer and circles are responsive and added landing assets ship in static build',()=>{
 const css=read('web/dashboard.css'),landing=read('web/landing.css'),builder=read('scripts/build-web.cjs');
 assert.match(css,/#squareRightDock \.dockCircle\s*\{[\s\S]*?border-radius:50%/);
 assert.match(css,/body.dashboard:not\(\.opening\) #echoChat\{\s*inset:12px 92px 12px 282px/);
 assert.match(css,/pointer-events:none/);assert.match(css,/@media\(max-width:650px\)/);
 assert.match(landing,/#landingThemes\{position:fixed;right:[^;]+;bottom:/);
 assert.ok(builder.includes("'landing.css','launch-theme.js'"));
});
