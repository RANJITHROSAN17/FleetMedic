/* EXPERIMENTAL: requires an HTTPS same-origin deployment and verified OAuth settings.
   Never put access keys, client secrets, or confidential data in config.json. */
'use strict';
let config, token=null; const $=id=>document.getElementById(id), output=$('output');
const enc=new TextEncoder();
function b64(bytes){return btoa(String.fromCharCode(...bytes)).replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,'')}
function random(){return b64(crypto.getRandomValues(new Uint8Array(32)))}
function actions(on){document.querySelectorAll('.action').forEach(b=>b.disabled=!on)}
function signedIn(on){$('login').hidden=on;$('logout').hidden=!on;actions(on);$('session').textContent=on?'Signed in for this browser session.':'Sign in with your judge account to continue.'}
async function beginLogin(){
 const state=random(),verifier=random();sessionStorage.setItem('fm_state',state);sessionStorage.setItem('fm_verifier',verifier);
 const challenge=b64(new Uint8Array(await crypto.subtle.digest('SHA-256',enc.encode(verifier))));
 const p=new URLSearchParams({response_type:'code',client_id:config.clientId,redirect_uri:config.redirectUri,scope:'openid',state,code_challenge:challenge,code_challenge_method:'S256'});
 location.assign(config.cognitoDomain+'/oauth2/authorize?'+p.toString());
}
async function callback(){
 const url=new URL(location.href),code=url.searchParams.get('code'),state=url.searchParams.get('state');
 if(!code){if(url.searchParams.has('error'))throw Error('Sign-in was not completed.');return}
 const expected=sessionStorage.getItem('fm_state'),verifier=sessionStorage.getItem('fm_verifier');sessionStorage.removeItem('fm_state');sessionStorage.removeItem('fm_verifier');history.replaceState({},'',url.pathname);
 if(!expected||state!==expected||!verifier)throw Error('Sign-in state validation failed.');
 const body=new URLSearchParams({grant_type:'authorization_code',client_id:config.clientId,code,redirect_uri:config.redirectUri,code_verifier:verifier});
 const r=await fetch(config.cognitoDomain+'/oauth2/token',{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body});
 if(!r.ok)throw Error('Token exchange failed.');const data=await r.json();if(!data.access_token)throw Error('No access token returned.');token=data.access_token;
}
async function invoke(button){
 if(!token)return;if(button.dataset.path==='/reset'&&!confirm('Delete your current simulated incident and receipt?'))return;actions(false);output.textContent='Working…';
 try{const r=await fetch(config.apiBase+button.dataset.path,{method:button.dataset.method,headers:{Authorization:'Bearer '+token},cache:'no-store'});const data=await r.json();output.textContent=JSON.stringify(data,null,2);if(r.status===401){token=null;signedIn(false)}else if(r.ok&&button.dataset.path==='/diagnosis'&&button.dataset.method==='POST'){await pollDiagnosis()}}catch(e){output.textContent='Request failed. The demo service may be unavailable.'}finally{actions(Boolean(token))}
}
async function pollDiagnosis(){
 for(let i=0;i<60;i++){
  await new Promise(resolve=>setTimeout(resolve,3000));
  const r=await fetch(config.apiBase+'/diagnosis',{headers:{Authorization:'Bearer '+token},cache:'no-store'});
  if(r.status===401){token=null;signedIn(false);throw Error('Session expired')}
  if(!r.ok)throw Error('Unable to check diagnosis status');
  const data=await r.json();output.textContent=JSON.stringify(data,null,2);
  if(data.status==='COMPLETE'||data.status==='FAILED')return;
 }
 output.textContent+='\nThe diagnosis is still pending; check again later.';
}
(async()=>{actions(false);try{
 const r=await fetch('./config.json',{cache:'no-store'});if(!r.ok)throw Error('Demo is not configured.');config=await r.json();
 const domain=new URL(config.cognitoDomain);const redirect=new URL(config.redirectUri,location.href);const api=new URL(config.apiBase,location.href);
 if(domain.protocol!=='https:'||redirect.origin!==location.origin||api.origin!==location.origin||!config.clientId)throw Error('Invalid demo configuration.');
 config.apiBase=api.pathname.replace(/\/$/,'');await callback();signedIn(Boolean(token));
 $('login').onclick=()=>beginLogin().catch(()=>{output.textContent='Unable to start sign-in.'});$('logout').onclick=()=>{token=null;signedIn(false);output.textContent='Signed out of this page. To end your identity-provider session, close your browser or use the configured identity-provider logout.'};document.querySelectorAll('.action').forEach(b=>b.onclick=()=>invoke(b));
 }catch(e){$('session').textContent='Demo not configured.';output.textContent='The hosted demo is not ready. '+e.message;$('login').disabled=true}})();
