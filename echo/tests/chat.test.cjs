const test=require('node:test'), assert=require('node:assert/strict'), chat=require('../web/chat-engine.js');
test('friendly greetings are local and mood aware',()=>{
 assert.equal(chat.reply('Hey Echo!','Chill').route,'local');
 assert.notEqual(chat.reply('Hey Echo!','Chill').text,chat.reply('Hey Echo!','Sleepy').text);
});
test('encouragement and honest capability replies stay local',()=>{
 assert.equal(chat.reply('I need some motivation').route,'local');
 assert.match(chat.reply('What can you do?').text,/not a full conversational AI/);
});
test('current information routes to Google and encodes query',()=>{
 assert.equal(chat.reply("What's the weather today?").route,'google');
 assert.equal(new URL(chat.googleUrl('a&b ? #')).searchParams.get('q'),'a&b ? #');
});
test('complex requests route to ChatGPT rather than made-up answers',()=>{
 assert.equal(chat.reply('Explain the physics of orbital mechanics').route,'chatgpt');
 assert.equal(chat.reply('hello, write a full backend for my app').route,'chatgpt');
});
test('distress language gets a local supportive response',()=>{
 const response=chat.reply('I want to hurt myself');assert.equal(response.route,'local');assert.match(response.text,/support from a real person/);
});
