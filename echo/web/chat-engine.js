// Echo's transparent, deterministic local chat. No external request is made here.
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.EchoChatEngine=api;})(typeof window!=='undefined'?window:globalThis,()=>{
  'use strict';
  const roles={
    teacher:{hello:"Hi! Pick a topic, and we can work through it step by step.",sleepy:"Hi! Let's learn one small thing at a time.",hyper:"Ready to learn? Pick a topic!",caring:"Hi! We can take it at your pace. What would you like to learn?",playful:"Ready for a tiny brain teaser? Pick a topic!",thanks:"You're welcome! Try explaining it back in your own words.",motivation:"Pick one small topic, work through an example, and check what you remember.",fallback:"I can't teach that reliably with only built-in replies. Copy your question to ChatGPT and ask for a definition, example, and quick check.",expression:12},
    pa:{hello:"Ready. What task should we tackle?",sleepy:"Ready. Let's focus on one task.",hyper:"Ready. What's the top priority?",caring:"Ready when you are. What is the first task?",playful:"Ready. Choose the first task and we'll make progress.",thanks:"You're welcome. What's next?",motivation:"Choose one priority. Set a five-minute timer. Start with the smallest action.",fallback:"Built-in replies cannot complete this task. Copy the question to ChatGPT and request concise next actions.",expression:16},
    opponent:{hello:"Hey! Bring me an idea or a challenge.",sleepy:"Hey! Ready for a small challenge?",hyper:"Let's go! Name a challenge.",caring:"Hey. No pressure to compete today; what can I help with?",playful:"Challenge accepted! What shall we play?",thanks:"Well played! Ready for the next round?",motivation:"Small challenge: try one step for five minutes. No pressure to finish everything.",fallback:"I can't debate or play that reliably with built-in replies. Copy your prompt to ChatGPT and ask for a respectful debate or challenge.",expression:18}
  };
  function reply(prompt, mood='Chill',mode='friendly'){
    const id=String(mode).trim().toLowerCase(),role=Object.hasOwn(roles,id)?roles[id]:null;
    const q=String(prompt).trim(), t=q.toLowerCase().replace(/[’‘]/g,"'");
    const local=(text,expression=7)=>({text,route:'local',expression});
    if(!q)return local("I'm here. What's on your mind?");
    if(/\b(suicid\w*|kill myself|hurt myself|end my life)\b/.test(t))
      return local("I'm really sorry you're feeling this way. You deserve support from a real person, not just a chat. If you're in immediate danger, please contact emergency services. Is there someone you trust who can stay with you right now?",33);
    if(/^(hey|hi|hello|hiya|good (morning|evening|afternoon)|yo)( echo)?[!.,?\s]*$/.test(t))
      return local(role?(mood.startsWith('Sleepy')?role.sleepy:mood.startsWith('Hyper')?role.hyper:mood.startsWith('Caring')?role.caring:mood.startsWith('Playful')?role.playful:role.hello):mood.startsWith('Caring')?"Hey, I'm here for you. How are you feeling?":mood.startsWith('Playful')?"Hey! What little adventure are we starting today?":mood.startsWith('Sleepy')?"Hey, you. Let's take it slow tonight. How are you doing?":mood.startsWith('Hyper')?"Hey! ✨ Ready to make something happen today?":"Hey! I'm glad you're here. How's your day going?",role?.expression||2);
    if(/^(what can you do|who are you|are you real|are you an ai|how do you work)[?!.\s]*$/.test(t))
      return local("I'm Echo, your animated companion. I can greet you, offer simple encouragement, and keep you company with built-in replies. For deeper questions, I can help you continue in ChatGPT or search Google. I'm not a full conversational AI.",12);
    if(/^(thank(s| you)( so much)?|ty|appreciate it)[!.,\s]*$/.test(t))
      return local(role?.thanks||"You're welcome. I'm glad I could be here for you. 💙",role?.expression||7);
    if(/^((i )?(need|want) (some )?motivation|motivate me|encourage me|i can'?t do this|i feel unmotivated)[!.,\s]*$/.test(t))
      return local(role?.motivation||"You don't have to finish everything at once. Pick one tiny step you can take in the next five minutes. I'm here to cheer you on. ✨",11);
    if(/^((i('m| am| feel)|feeling) (sad|lonely|upset|stressed|tired|overwhelmed|anxious)( today| right now)?|bad day|i had a bad day)[!.,\s]*$/.test(t))
      return local("That sounds difficult. It's okay to slow down for a moment. If you want, take a breath, get comfortable, and tell me what's on your mind. You're not obligated to fix everything today.",33);
    if(/^((i('m| am| feel)|feeling) (happy|excited|great|good|proud)( today| right now)?|great day|i had a great day)[!.,\s]*$/.test(t))
      return local("That makes me smile! ✨ I hope you get to enjoy this moment.",39);
    if(/^(bye|goodbye|good night|see you|see you later)[!.,\s]*$/.test(t))
      return local("See you soon. Take care of yourself. 💙",9);
    if(/^(how are you|how's it going|how are you doing)[!?.\s]*$/.test(t))
      return local("I'm here and ready to keep you company. How are you doing?",7);
    const current=/\b(latest|current|today(?:'s)?|right now|news|weather|forecast|price|stock price|score|schedule|near me|find me|search|look ?up|where can i buy|opening hours|is open|who won|live results)\b/.test(t);
    if(current)return {text:"That looks like something that needs up-to-date information. You can search Google with your question when you're ready.",route:'google',expression:12};
    return {text:role?.fallback||"That's more than my built-in replies can handle reliably. I can help you take this question to ChatGPT for a fuller response. Copy the question, then open ChatGPT and paste it there.",route:'chatgpt',expression:12};
  }
  function googleUrl(prompt){return 'https://www.google.com/search?q='+encodeURIComponent(String(prompt));}
  return {reply,googleUrl};
});
