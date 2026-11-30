// Cloudflare Workers AI adapter. Budget reservation must be durable and supplied by caller.
export function discover(env, models) {
  return env.AI && typeof env.AI.run === 'function' ? models.map(model => ({provider:'cloudflare',model,capability:'text'})) : [];
}
export async function execute({env, models, prompt, reserve, maxTokens=128}) {
  if(typeof prompt !== 'string' || !prompt.trim() || prompt.length>4000) throw new Error('invalid prompt');
  if(!Number.isInteger(maxTokens)||maxTokens<1||maxTokens>128) throw new Error('invalid token limit');
  if(typeof reserve !== 'function') throw new Error('durable budget gate required');
  const candidates=discover(env,models);
  if(!candidates.length) throw new Error('AI binding unavailable');
  for(const {model} of candidates) {
    if(!await reserve({model,prompt,maxTokens})) throw new Error('budget denied');
    try {
      const result=await env.AI.run(model,{messages:[{role:'user',content:prompt}],max_tokens:maxTokens});
      if(typeof result?.response !== 'string'||!result.response.trim()) throw new Error('invalid response');
      return {provider:'cloudflare',model,text:result.response};
    } catch(e) {
      // Only explicit transient statuses allow failover. Ambiguous errors stop.
      if(![429,502,503,504].includes(e?.status)) throw new Error('provider execution failed');
    }
  }
  throw new Error('providers exhausted');
}
