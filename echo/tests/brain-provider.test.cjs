const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

test('actual Python Brain provider regressions run without live credentials', () => {
  const root = path.resolve(__dirname, '../../');
  const launcher = process.platform === 'win32' ? 'python' : 'python3';
  const env = {...process.env, PYTHONUTF8: '1'};
  // Tests only use synthetic keys/providers; never inherit actual provider credentials.
  for (const key of ['GEMINI_API_KEY','GOOGLE_API_KEY','GOOGLE_APPLICATION_CREDENTIALS','SQUARE_AI_PROVIDER','GEMINI_MODEL']) delete env[key];
  const res = spawnSync(launcher, ['-m','unittest','discover','-s','tests','-p','test_brain_provider.py'], {
    cwd: root, env, encoding: 'utf8', timeout: 30000
  });
  assert.equal(res.status, 0, res.error?.message || res.stderr || res.stdout);
});
