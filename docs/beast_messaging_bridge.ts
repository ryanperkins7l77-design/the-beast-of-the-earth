import "jsr:@supabase/functions-js/edge-runtime.d.ts";
const expected="REPLACE_WITH_SHA256_OF_SERVER_RELAY_SECRET";
function reply(status:number,body:unknown){return new Response(JSON.stringify(body),{status,headers:{"Content-Type":"application/json","Cache-Control":"no-store"}})}
Deno.serve(async(req:Request)=>{
 if(req.method!=="POST")return reply(405,{error:"Method not allowed"});
 const supplied=req.headers.get("x-beast-relay-key")||"";
 if(!/^[a-f0-9]{64}$/.test(supplied))return reply(403,{error:"Access denied"});
 const actual=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",new TextEncoder().encode(supplied))),v=>v.toString(16).padStart(2,"0")).join("");
 let diff=0;for(let i=0;i<64;i++)diff|=actual.charCodeAt(i)^expected.charCodeAt(i);
 if(diff!==0)return reply(403,{error:"Access denied"});
 try{
 const raw=await req.text();if(raw.length>390000)return reply(413,{error:"Payload too large"});
 const body=JSON.parse(raw);
 if(!["create","accept","decline","read","send","revoke"].includes(body.p_action)||! /^[a-f0-9]{64}$/.test(body.p_hash)||! /^[a-f0-9-]{36}$/.test(body.p_id))return reply(400,{error:"Invalid request"});
 const key=Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");const url=Deno.env.get("SUPABASE_URL");
 if(!key||!url)return reply(503,{error:"Relay unavailable"});
 const upstream=await fetch(url+"/rest/v1/rpc/beast_relay",{method:"POST",headers:{apikey:key,Authorization:"Bearer "+key,"Content-Type":"application/json"},body:JSON.stringify({p_action:body.p_action,p_id:body.p_id,p_hash:body.p_hash,p_payload:body.p_payload||{}})});
 if(!upstream.ok)return reply(upstream.status>=500?502:403,{error:"Relay rejected operation"});
 return new Response(await upstream.text(),{status:200,headers:{"Content-Type":"application/json","Cache-Control":"no-store"}});
 }catch{return reply(502,{error:"Relay unavailable"})}
});