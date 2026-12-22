// Run with Node and Playwright Chromium available. No server or network required.
const assert = require('node:assert/strict');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const { chromium } = require('playwright');

async function run() {
  const browser = await chromium.launch({executablePath:process.env.CHROMIUM_PATH});
  try {
    const url = pathToFileURL(path.resolve(__dirname, '../avatar/index.html')).href;
    const page = await browser.newPage({offline: true, reducedMotion: 'reduce'});
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    page.on('requestfailed', request => errors.push(request.url()));
    for (const [width, height] of [[240,240], [360,740], [640,360], [990,660]]) {
      await page.setViewportSize({width, height});
      await page.goto(url + '?companion=1');
      assert(await page.evaluate(() => idle && paused &&
        ctx.getImageData(0,0,1,1).data[3] === 0 &&
        performance.getEntriesByType('resource').every(e => !e.name.includes('/art/'))));
      await page.click('#pause');
      await page.waitForFunction(() => t > 0.1);
      await page.keyboard.press('Escape');
      const stop = await page.evaluate(() => t);
      await page.waitForTimeout(150);
      assert(await page.evaluate(value => closed && t === value, stop));
      await page.click('#restoreEcho');
      await page.waitForFunction(value => t > value, stop);
      await page.click('#compact');
      await page.evaluate(() => Promise.all(images.map(image => image.decode())));
      const buttons = page.locator('#worlds button');
      assert.equal(await buttons.count(), 5);
      for (const button of await buttons.all()) {
        const rect = await button.boundingBox();
        assert(rect && rect.x >= 0 && rect.y >= 0 &&
          rect.x + rect.width <= width && rect.y + rect.height <= height);
        await button.click();
        assert.equal(await button.getAttribute('aria-pressed'), 'true');
      }
      await page.click('#compact');
      await page.click('#hideEcho');
      assert(await page.isVisible('#restoreEcho'));
    }
    await page.goto(url + '?companion=1');
    const hit=page.locator('#hit');
    const rect=await hit.boundingBox();
    const initialFace=await page.evaluate(()=>f);
    await page.mouse.move(rect.x+rect.width/2, rect.y+rect.height/2);
    await page.mouse.down();
    await page.mouse.move(985,325,{steps:6});
    await page.mouse.up();
    assert.equal(await page.evaluate(()=>anchor.x),1);
    assert.equal(await page.evaluate(()=>f),initialFace);
    await page.click('#pinEcho');
    assert(await page.isDisabled('#dockEcho'));
    await hit.click();
    assert.notEqual(await page.evaluate(()=>f),initialFace);
    await page.click('#pinEcho');
    await page.selectOption('#dockEcho','bottom');
    assert.equal(await page.evaluate(()=>anchor.y),1);
    await hit.press('Shift+ArrowLeft');
    assert.equal(await page.evaluate(()=>anchor.x),0);
    await page.goto(url);
    await page.evaluate(() => Promise.all([atlas, ...festivalArt].map(image => image.decode())));
    await page.click('#enter');
    await page.click('#home');
    assert(await page.isVisible('#enter'));
    // Reduced motion starts with a static pose and keeps manual controls usable.
    await page.evaluate(()=>playRoutine('idle'));
    await page.click('#custom');
    await page.click('#routine');
    assert.equal(await page.evaluate(()=>poseAt(t).state),'asleep');
    await page.click('#hello');
    assert.equal(await page.evaluate(()=>poseAt(t).state),'idle');
    await page.click('#pause');
    await page.click('#custom');
    await page.click('#routine');
    await page.waitForFunction(()=>poseAt(t).state==='yawn');
    await page.click('#pause');
    const frozen=await page.evaluate(()=>t);
    await page.waitForTimeout(120);
    assert.equal(await page.evaluate(()=>t),frozen);
    await page.click('#pause');
    await page.click('#hello');
    await page.waitForFunction(()=>poseAt(t).state==='stretch');
    await page.click('#enter');
    assert.equal(await page.evaluate(()=>opening),false);
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
}
run().catch(error => { console.error(error); process.exitCode = 1; });
