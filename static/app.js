const $ = id => document.getElementById(id);
const icons = {
 pin:'M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 1 1 16 0M15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
 down:'m6 9 6 6 6-6',receipt:'M5 22V2l3 2 4-2 4 2 3-2v20l-3-2-4 2-4-2zM9 9h6m-6 5h4',
 person:'M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21a8 7 0 0 1 16 0',
 tune:'M3 7h3m5 0h10M3 17h10m5 0h3M11 7a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0M18 17a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0',
 arrow:'M12 20V4m-7 7 7-7 7 7',go:'M6 18 18 6M6 6h12v12',
 mic:'M9 5a3 3 0 1 1 6 0v7a3 3 0 1 1-6 0zM5 11a7 7 0 0 0 14 0m-7 7v4',
 bag:'M4 7h16l1 14H3zM8 9V6a4 4 0 0 1 8 0v3',
 shield:'M12 2 3 6q0 12 9 16 9-4 9-16zM8 12l3 3 5-6',
 spark:'M10 3Q9 12 2 12q7 1 8 9 1-8 8-9-7 0-8-9m9-1v6m-3-3h6',
 leaf:'M3 21 15 9M6 18C-2 3 16 7 21 2c1 16-6 20-15 16Z',
  wallet:'M20 9V6H5a2 2 0 1 1 0-4h13v4M3 4v15q0 2 2 2h15V9M21 11h-6v5h6z',
  menu:'M4 7h16M4 12h16M4 17h16',people:'M16 21v-2a4 4 0 0 0-8 0m4-8a4 4 0 1 0 0-8 4 4 0 0 0 0 8m5 2a3 3 0 0 1 4 3m-1-8a3 3 0 0 1 0-6',help:'M9.5 9a2.8 2.8 0 1 1 4.7 2c-1.1.8-2.2 1.2-2.2 3m0 4h.01M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20'
};
function icon(node,name){
 node.innerHTML=`<svg aria-hidden="true" viewBox="0 0 24 24"><path d="${icons[name]}"/></svg>`;
}
document.querySelectorAll('i').forEach(el=>icon(el,el.dataset.icon));
function add(parent,tag,text='',cls=''){
 const node=document.createElement(tag);
 node.className=cls;
 node.textContent=text;
 parent.append(node);
 return node;
}
function button(parent,label,fn,cls='outline'){
 const b=add(parent,'button',label,cls);
 b.type='button'; b.onclick=fn;
 return b;
}
const soundModes={
 calm:{label:'Calm',tempo:66,wave:'sine',notes:[261.63,329.63,392,523.25,392,329.63,293.66,329.63]},
 energetic:{label:'Energetic',tempo:108,wave:'triangle',notes:[261.63,329.63,392,523.25,392,329.63,293.66,392]},
 focus:{label:'Focus',tempo:80,wave:'sine',notes:[261.63,293.66,329.63,392,440,392,329.63,293.66]}
};
const soundState={mode:localStorage.getItem('twiggy-sound-mode')||'calm',volume:Number(localStorage.getItem('twiggy-sound-volume')||0.05),context:null,master:null,timer:null,step:0,playing:false};
function soundStatus(text){$('soundStatus').textContent=text}
function updateSoundUI(){
 const mode=soundModes[soundState.mode];
 document.querySelectorAll('[data-sound-mode]').forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.soundMode===soundState.mode)));
 $('soundVolume').value=soundState.volume;
 $('soundPlay').textContent=soundState.playing?'Pause sound':'Play '+mode.label.toLowerCase();
 if(!soundState.playing)soundStatus('Sound is off');
}
function playTone(frequency,duration,when,wave,gainValue){
 const oscillator=soundState.context.createOscillator();
 const gain=soundState.context.createGain();
 oscillator.type=wave;oscillator.frequency.value=frequency;
 gain.gain.setValueAtTime(0,when);gain.gain.linearRampToValueAtTime(gainValue,when+0.025);gain.gain.exponentialRampToValueAtTime(0.001,when+duration);
 oscillator.connect(gain);gain.connect(soundState.master);oscillator.start(when);oscillator.stop(when+duration+0.04);
}
function scheduleSound(){
 if(!soundState.playing)return;
 const mode=soundModes[soundState.mode],beat=60/mode.tempo,note=mode.notes[soundState.step%mode.notes.length];
 const now=soundState.context.currentTime;
 playTone(note,beat*.72,now,mode.wave,.18);
 if(soundState.step%4===0)playTone(note/2,beat*1.6,now,'sine',.045);
 soundState.step+=1;soundState.timer=setTimeout(scheduleSound,beat*1000);
}
async function toggleSound(){
 if(soundState.playing){
  soundState.playing=false;clearTimeout(soundState.timer);if(soundState.context)soundState.context.suspend();updateSoundUI();return;
 }
 const AudioContext=window.AudioContext||window.webkitAudioContext;
 if(!AudioContext){soundStatus('Audio is not supported in this browser');return}
 if(!soundState.context){soundState.context=new AudioContext();soundState.master=soundState.context.createGain();soundState.master.gain.value=soundState.volume;soundState.master.connect(soundState.context.destination)}
 await soundState.context.resume();soundState.step=0;soundState.playing=true;soundStatus('Playing '+soundModes[soundState.mode].label.toLowerCase()+' soundscape');updateSoundUI();scheduleSound();
}
function chooseSoundMode(mode){
 soundState.mode=mode;localStorage.setItem('twiggy-sound-mode',mode);
 if(soundState.playing){clearTimeout(soundState.timer);soundState.step=0;scheduleSound()}
 updateSoundUI();
 if(soundState.playing)soundStatus('Playing '+soundModes[mode].label.toLowerCase()+' soundscape');
}
function setSoundVolume(value){
 soundState.volume=Number(value);localStorage.setItem('twiggy-sound-volume',String(soundState.volume));
 if(soundState.master)soundState.master.gain.value=soundState.volume;
}
let token=sessionStorage.getItem('twiggy')??localStorage.getItem('twiggy'), state, busy=false, signup=false;
const scope=sessionStorage.getItem('workspace')||'';
const thread=crypto.randomUUID();
function switchScope(id){
 sessionStorage.setItem('workspace',id);
 location.reload();
}
function setSession(value){
 token=value;
 sessionStorage.setItem('twiggy',value);
 localStorage.setItem('twiggy',value);
}
function forgetSession(){
  sessionStorage.removeItem('groupCode');
 if(localStorage.getItem('twiggy')===token)localStorage.removeItem('twiggy');
 // A signed-out tab must not automatically adopt a different tab's login.
 sessionStorage.setItem('twiggy','');
 sessionStorage.removeItem('workspace');
 location.reload();
}
const notice=text=>$('notice').textContent=text;
async function request(path,data,method){
 const response=await fetch('/api/'+path,{
  method:method || (data?'POST':'GET'),
  headers:{Authorization:'Bearer '+token,'Content-Type':'application/json','X-Workspace':scope,'X-Conversation':thread},
  signal:AbortSignal.timeout(path==='events'?110000:25000),
  body:JSON.stringify(data)
 });
  if(!response.ok){
   if(path==='chat' && [502,503,504].includes(response.status))throw new TypeError('Service temporarily unavailable.');
  if(response.status===401 && path!=='login'){forgetSession();throw Error('Session expired.')}
  if(response.status===404 && scope && ['state','events'].includes(path))switchScope('');
  const error=await response.json().catch(()=>({detail:'Service unavailable. Try again.'}));
  throw Error(Array.isArray(error.detail)?error.detail[0].msg:error.detail||'Request failed');
 }
 return response;
}
async function api(...args){return (await request(...args)).json()}
async function stream(path,data,onEvent){
 const response=await request(path,data);
 const reader=response.body.pipeThrough(new TextDecoderStream()).getReader();
 let buffer='';
 while(true){
  const {done,value}=await reader.read();
  if(done)return;
  const parts=(buffer+value).split('\n\n');
  buffer=parts.pop();
  for(const part of parts)if(part.startsWith('data: '))onEvent(JSON.parse(part.slice(6)));
 }
}
const money=n=>'₹'+n.toLocaleString('en-IN');
const trackingSteps=['PLACED','ACCEPTED','PREPARING','OUT_FOR_DELIVERY','DELIVERED'];
function closeSidebar(){ $('sidebar').hidden=true; }
function openNavigation(){ $('sidebar').hidden=false; }
function statusLabel(status){return status.replaceAll('_',' ').toLowerCase().replace(/^./,c=>c.toUpperCase())}
const statusRank={PLACED:0,ACCEPTED:1,PREPARING:2,OUT_FOR_DELIVERY:3,DELIVERED:4,CANCELLED:5};
const simulatedPartners=[
 {name:'Aarav Mehta',phone:'+91 ••••• 4821',vehicle:'bike',rating:4.8,id:'DP-DEMO01'},
 {name:'Priya Nair',phone:'+91 ••••• 7314',vehicle:'scooter',rating:4.9,id:'DP-DEMO02'},
 {name:'Kabir Singh',phone:'+91 ••••• 926A',vehicle:'bike',rating:4.7,id:'DP-DEMO03'},
 {name:'Ananya Rao',phone:'+91 ••••• 1188',vehicle:'scooter',rating:4.8,id:'DP-DEMO04'}
];
function partnerFor(order){
 if(order.delivery_partner)return order.delivery_partner;
 const index=parseInt((order.order_id||'0').slice(-2),16)%simulatedPartners.length;
 return simulatedPartners[index];
}
function mergeOrders(incoming){
 return incoming.map(next=>{
  const current=state.orders.find(order=>order.order_id===next.order_id);
  // SSE snapshots can cross a write in flight. Never let an older status
  // resurrect a cancelled order or move a delivery backwards.
  return current && statusRank[current.status]>statusRank[next.status]?current:next;
 });
}
function appendDeliveryMap(parent,order){
 const progress=Math.max(0,trackingSteps.indexOf(order.status))/(trackingSteps.length-1);
 const map=add(parent,'div','','delivery-map');
 map.setAttribute('role','img');
 map.setAttribute('aria-label','Simulated live map from the restaurant to your delivery address');
 map.innerHTML='<svg viewBox="0 0 320 150" aria-hidden="true"><path class="map-road" d="M-10 118 C48 100 56 34 121 54 S190 133 250 83 300 30 330 41"></path><path class="map-route" d="M15 110 C62 96 65 43 121 54 S190 122 246 82 293 39 315 42"></path><path class="map-road faint" d="M36 0 82 150M202 0 155 150M273 0 208 150"></path></svg>';
 const marker=add(map,'span','','delivery-marker');
 marker.style.left=`calc(8% + ${Math.round(progress*82)}%)`;
 marker.style.top=`${Math.round(70 - progress*35)}%`;
 add(map,'span','Restaurant','map-label map-restaurant');
 add(map,'span','You','map-label map-destination');
 const mapMeta=add(parent,'div','','delivery-map-meta');
 add(mapMeta,'strong',order.status==='DELIVERED'?'Delivered':order.status==='OUT_FOR_DELIVERY'?'Arriving now':'Live simulated map');
 add(mapMeta,'small',`${order.items?.[0]?.restaurant||'Restaurant'} → ${state.profile.address}, ${state.profile.city}`);
 return map;
}
function appendChatDelivery(answer,order){
 const card=add(answer,'div','','chat-delivery-card');
 const head=add(card,'div','','row');
 add(head,'strong','Delivery update');
 add(head,'span','#'+order.order_id,'tag order-number push');
 appendDeliveryMap(card,order);
 const partner=add(card,'div','','chat-delivery-partner');
 add(partner,'strong','Your delivery partner');
 const deliveryPartner=partnerFor(order);
 add(partner,'p',`${deliveryPartner.name} · ${deliveryPartner.vehicle} · ★ ${deliveryPartner.rating}`);
 add(partner,'small',`${deliveryPartner.phone} · ID ${deliveryPartner.id}`);
 const row=add(card,'div','','row');
 button(row,'Open live map',()=>showDelivery(order),'primary');
 button(row,'Message partner',()=>showDelivery(order),'text');
}
function showDelivery(order){
 const body=$('deliveryBody');body.replaceChildren();
 add(body,'small','#'+order.order_id+' · '+statusLabel(order.status));
 appendDeliveryMap(body,order);
 const timeline=add(body,'div','','delivery-timeline');
 const current=trackingSteps.indexOf(order.status);
 for(const [index,step] of trackingSteps.entries()){
  const row=add(timeline,'div','',index<=current?'complete':'');
  add(row,'span',index<current?'✓':index===current?'●':'○','delivery-dot');
  add(row,'span',statusLabel(step));
 }
 {
  const deliveryPartner=partnerFor(order);
  const partner=add(body,'div','','delivery-partner');
  add(partner,'strong','Your delivery partner');
  add(partner,'p',`${deliveryPartner.name} · ${deliveryPartner.vehicle} · ★ ${deliveryPartner.rating}`);
  add(partner,'small',`${deliveryPartner.phone} · ID ${deliveryPartner.id}`);
 }
 if(order.delivery_instructions)add(body,'p',`Instructions: ${order.delivery_instructions}`,'delivery-note');
 if(order.delivery_messages?.length){
  const messages=add(body,'div','','delivery-messages');add(messages,'strong','Your messages');
  for(const entry of order.delivery_messages)add(messages,'small',entry.text);
 }
 if(!['CANCELLED','DELIVERED'].includes(order.status)){
  const form=add(body,'form','','delivery-form');
  const instructions=add(form,'label','Delivery instructions');const instructionInput=add(instructions,'textarea');instructionInput.rows=2;instructionInput.maxLength=280;instructionInput.placeholder='e.g. Leave it with reception';instructionInput.value=order.delivery_instructions;
  const message=add(form,'label','Message the delivery partner');const messageInput=add(message,'input');messageInput.maxLength=280;messageInput.placeholder='e.g. I am at the lobby';
  const feedback=add(form,'p','','delivery-feedback');
  const submit=add(form,'button','Save instructions and send message','primary');submit.type='submit';
  form.onsubmit=async event=>{event.preventDefault();submit.disabled=true;feedback.textContent='Saving…';try{const updated=await api('orders/'+order.order_id+'/delivery',{instructions:instructionInput.value,message:messageInput.value});state.orders=state.orders.map(item=>item.order_id===updated.order_id?updated:item);render();showDelivery(updated)}catch(error){feedback.textContent=error.message;submit.disabled=false}};
 }
 $('delivery').showModal();
}
function render(){
 const p=state.profile;
  renderWorkspace();
  $('groupOpen').hidden=!!scope;
 $('city').textContent=p.city;
 $('signin').textContent=state.email?'Account':'Sign in';
 $('details').replaceChildren();
 const diets={veg:'Vegetarian',jain:'Jain',nonveg:'Non-veg',eggetarian:'Eggetarian'};
 for(const [symbol,label,value] of [['leaf','Diet',diets[p.diet]],['shield','Allergens',p.allergens.join(', ').replaceAll('_',' ')||'None set'],['wallet','Budget',money(p.budget)]]){
  const row=add($('details'),'div','','row');
  icon(add(row,'i'),symbol);add(row,'span',label);
  add(row,'strong',value,'push'+(symbol==='leaf'?' tag':''));
 }
 const cart=state.cart;
 const count=cart.items.reduce((s,i)=>s+i.quantity,0);
 $('count').textContent=count+(count===1?' item':' items');
 $('empty').hidden=count>0;
  const basket=$('basket');basket.replaceChildren();
  const limits=[];
  if(cart.excluded.length)limits.push('No '+cart.excluded.join(', ').replaceAll('_',' '));
  if(cart.order_diet)limits.push(diets[cart.order_diet]);
  if(cart.budget<p.budget)limits.push('Up to '+money(cart.budget));
  if(limits.length)add(basket,'small','This order: '+limits.join(' · '),'range');
  for(const issue of cart.issues)add(basket,'p',issue,'range').role='alert';
 if(!count)return;
 const groups=new Map();
 for(const i of cart.items){
  if(!groups.has(i.restaurant_id))groups.set(i.restaurant_id,[]);
  groups.get(i.restaurant_id).push(i);
 }
 for(const group of groups.values()){
  const title=add(basket,'div','','row');
  add(title,'strong',group[0].restaurant);
  add(title,'small',Math.max(...group.map(i=>i.eta_minutes))+' min','push');
  for(const i of group){
  const line=add(basket,'div','','line');
  add(line,'strong',i.name);add(line,'small',i.veg_type+' · '+(i.allergens.join(', ')||'No listed allergens'));
  const row=add(line,'div','','row');
  button(row,'−',()=>edit(i,-1)).ariaLabel='Decrease '+i.name;
  add(row,'span',i.quantity);
  button(row,'+',()=>edit(i,1)).ariaLabel='Increase '+i.name;
  add(row,'strong',money(i.price*i.quantity),'push');
  if(scope&&!state.workspace.shared.some(d=>d.id===i.id))button(line,'Share dish',()=>shareDish(i.id),'text');
  }
 }
 add(basket,'small',`${groups.size} ${groups.size===1?'delivery':'separate deliveries'} · ${money(cart.budget-cart.total)} left in budget`);
 const row=add(basket,'div','','row');add(row,'strong','Total');add(row,'strong',money(cart.total),'push');
  if(cart.issues.length)add(basket,'small','Checkout paused. Remove conflicting items or reduce servings.');
  else button(basket,'Review in chat',()=>ask('Review cart'),'primary');
 const clear=button(basket,'Clear cart',()=>{
  clear.textContent='Confirm clear';clear.onclick=()=>mutateCart({action:'clear'});
 },'text');
}
function edit(i,delta){return mutateCart({action:'set',dish_id:i.id,quantity:i.quantity+delta})}
async function mutateCart(params){
 if(busy)return false;
 busy=true;
 try{
  state.cart=await api('tools/add_to_cart',{...params,expected_revision:state.revision});
  state.revision=state.cart.revision;
  render();disableActions();$('cartMessage').textContent='';notice('Cart updated.');
  return true;
 }catch(error){$('cartMessage').textContent=error.message;$('menuError').textContent=error.message;return false}
 finally{busy=false}
}
function showChat(visible){
 $('resume').hidden=visible||!$('messages').children.length;
 $('conversation').hidden=!visible;
 $('intro').hidden=$('prompts').hidden=visible;
 $('input').placeholder=visible?'Tell Genie what to change…':'Try “Something spicy under ₹300, ready in 30 minutes”';
}
function bottom(){ $('messages').scrollTop=$('messages').scrollHeight }
function disableActions(){
 clearInterval(reviewTimer);
 document.querySelectorAll('.expiry').forEach(el=>el.remove());
 document.querySelectorAll('#messages button:not(.text)').forEach(b=>b.disabled=true);
}
let reviewTimer;
function actions(answer,result){
 const body=answer.querySelector('p');
 $('input').placeholder=result.choices?'Try “Is the second one spicy?” or “Add the first one”':result.kind==='preview'?'Ask about your cart or confirm below…':'Tell Genie what you’d like…';
 const fixes=Object.entries(result.corrections||{});
 if(fixes.length)add(answer,'small','I read '+fixes.map(([a,b])=>`“${a}” as “${b}”`).join(', ')+'.','correction');
 if(result.budget)add(answer,'small',`Search: ${result.budget} · Cart limit ${money(state.profile.budget)}`,'range');
 if(result.filters?.length)add(answer,'small',result.filters.join(' · '));
 if(result.suggestions?.length){
  const row=add(answer,'div','','row refine');
  for(const label of result.suggestions)button(row,label,()=>ask(label),'soft');
 }
 if(result.bundle){
  let total=0;
  for(const item of result.bundle){
   total+=item.price*item.quantity;
   add(answer,'strong',`${item.quantity} × ${item.name} · ${money(item.price*item.quantity)}`);
   add(answer,'small',`${item.restaurant} · ${item.eta_minutes} min · ${item.allergens.join(', ')||'No listed allergens'}`);
  }
  button(answer,'Add selection · '+money(total),()=>ask('Add selection'),'primary');
 }
 if(result.orders){
   for(const order of result.orders){
    const line=add(answer,'small','','order-list-item');
    add(line,'strong','#'+order.order_id,'order-number');
    add(line,'span',` · ${order.items[0].restaurant} · ${statusLabel(order.status)}`);
   }
   button(answer,'Manage orders',()=>$('orders').click());
  }
 if(result.order){
   body.replaceChildren();
   const message=result.text||`Order #${result.order.order_id}: ${statusLabel(result.order.status).toLowerCase()}.`;
   const marker='#'+result.order.order_id;
   const start=message.indexOf(marker);
   if(start<0)add(body,'span',message);
   else{
    add(body,'span',message.slice(0,start));
    add(body,'strong',marker,'order-number');
    add(body,'span',message.slice(start+marker.length));
   }
   appendChatDelivery(answer,result.order);
  }
 if(result.kind==='preview'){
  const bill=result.preview;
  add(answer,'small',`Deliver to ${state.profile.address}, ${state.profile.city}`);
  for(const delivery of bill.deliveries){
   const group=add(answer,'div','','line delivery');
   const head=add(group,'div','','row');
   add(head,'strong',delivery.restaurant);
   add(head,'span',`${delivery.eta_minutes} min · ${money(delivery.subtotal)}`,'push');
   for(const item of bill.items.filter(i=>i.restaurant_id===delivery.restaurant_id)){
    add(group,'small',`${item.quantity} × ${item.name} · ${money(item.price)} each · ${item.veg_type} · ${item.allergens.join(', ').replaceAll('_',' ')||'No listed allergens'}`);
   }
  }
  add(answer,'small',`${money(result.preview.total)} total · ${money(result.preview.budget-result.preview.total)} left in budget`,'range');
  const row=add(answer,'div','','row');
  const again=bill.status==='CONFIRM_AGAIN';
  const confirm=button(row,again?'Confirm again':'Yes, place order',()=>ask(again?'Confirm again':'Yes'),'primary');
  button(row,'Not now',()=>ask('No'));
  const expiry=add(answer,'small','','expiry');
  expiry.setAttribute('aria-live','off');
  function tick(){
   const seconds=Math.max(0,Math.ceil(bill.expires_at-Date.now()/1000));
   expiry.textContent=`Review valid for ${Math.floor(seconds/60)}:${String(seconds%60).padStart(2,'0')}`;
   if(seconds===0){
    clearInterval(reviewTimer);expiry.textContent='Review expired. Check the bill again to continue.';
    confirm.textContent='Review cart';confirm.onclick=()=>ask('Review cart');
   }
  }
  reviewTimer=setInterval(tick,1000);tick();
 }
 for(const [index,item] of (result.choices||[]).entries()){
  const b=button(answer,'',()=>ask('Add '+item.id,'Add '+item.name),'outline dish');
  const name=add(b,'span',`${index+1}. `+(result.quantity>1?result.quantity+' × ':'')+item.name);
  add(name,'small',`${item.restaurant} · ${item.eta_minutes} min · ★ ${item.rating}`);
  add(name,'small',`${item.veg_type} · Spice ${item.spice_level}/5 · ${item.allergens.join(', ').replaceAll('_',' ')||'No listed allergens'}`);
  add(b,'strong',money(item.price*(result.quantity||1))+' · Add');
 }
 if(result.can_refine){
  const row=add(answer,'div','','row refine');
  if(result.budget){
   button(row,'−₹50',()=>ask('-₹50'),'soft');
   button(row,'+₹50',()=>ask('+₹50'),'soft');
  }
  if(result.choices){
   button(row,'Cheaper',()=>ask('Anything cheaper?'),'soft');
   button(row,'Faster',()=>ask('Something faster'),'soft');
   button(row,'More options',()=>ask('Show more'),'soft');
  }
 }
 if(['help','blocked','question'].includes(result.kind))button(answer,'Browse menu',()=>$('browse').click(),'soft');
 if(window.speechSynthesis)button(answer,'Read aloud',()=>{
   speechSynthesis.cancel();
   const speech=new SpeechSynthesisUtterance(result.text);speech.lang='en-IN';speechSynthesis.speak(speech);
 },'text');
}
async function ask(text,label=text,retry=null){
 if(!text.trim() || busy || !state)return;
 busy=true;$('send').disabled=true;notice('');disableActions();showChat(true);
 $('input').value='';
 add($('messages'),'div',label,'mine');
 const answer=add($('messages'),'div','','answer');
 const trace=add(answer,'details');const summary=add(trace,'summary','Checking your request…');
 const body=add(answer,'p');bottom();
 function reveal(){
  const log=$('messages');
  log.scrollTop+=answer.getBoundingClientRect().top-log.getBoundingClientRect().top;
 }
 const turn=retry||{text,request_id:crypto.randomUUID(),revision:state.revision};
 let tools=[],received=false;
 const interrupted=e=>e instanceof TypeError || e.name==='TimeoutError' || e.name==='SyntaxError';
 function onEvent(event){
   if(event.tool){
    tools.push(event.tool.replaceAll('_',' '));
    summary.textContent=tools.join(' → ');
    const labels={search_restaurants:'Check menus and prices',view_cart:'Check your cart',add_to_cart:'Update items',preview_order:'Calculate the bill',place_order:'Submit your approval',track_order:'Check delivery progress',cancel_order:'Cancel the delivery',get_menu:'Read the menu'};
    const details=add(trace,'details');
    add(details,'summary',labels[event.tool]||event.tool);
    add(details,'small',event.tool+' '+JSON.stringify(event.args));
   }
   if(event.delta)body.textContent+=event.delta;
    if(event.done){
     received=true;
     body.textContent=event.done.text;
     if(!tools.length)trace.remove();
     else {summary.textContent='How Genie checked';answer.append(trace)}
     actions(answer,event.done);
    }
    reveal();
 }
 try{
  // Replay the exact nonce and original cart revision; never create a second turn.
  for(let attempt=0;;attempt++){
   try{
    await stream('chat',turn,onEvent);
    if(!received)throw new TypeError('The response was interrupted.');
    break;
   }catch(error){
    if(received||retry||attempt||!interrupted(error))throw error;
    trace.replaceChildren(summary);tools=[];body.textContent='';
    summary.textContent='Recovering your response…';
    await new Promise(resolve=>setTimeout(resolve,350));
   }
  }
  state=await api('state');render();
 }catch(error){
  if(!received && interrupted(error)){
   trace.remove();
   body.textContent='The connection dropped. Check the result using the same request.';
   button(answer,'Recover response',()=>ask(text,'Recover response',turn));
  }else{notice(error.message);if(!body.textContent)answer.remove()}
  await refreshState();
 }
 finally{busy=false;$('send').disabled=false;if(answer.isConnected)reveal()}
}
$('composer').onsubmit=e=>{e.preventDefault();ask($('input').value)};
$('input').onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();ask(e.target.value)}};
$('back').onclick=()=>showChat(false);
$('resume').onclick=()=>{showChat(true);bottom()};
document.querySelectorAll('[data-ask]').forEach(b=>b.onclick=()=>ask(b.dataset.ask));
const hour=Number(new Date().toLocaleString('en-GB',{hour:'2-digit',timeZone:'Asia/Kolkata'}));
const meal=hour<11?'breakfast':hour<16?'lunch':hour<19?'snack':'dinner';
$('timely').querySelector('span').textContent='Suggest a '+meal+' for me';
$('timely').onclick=()=>ask('Suggest '+({breakfast:'a mild South Indian breakfast',lunch:'a quick lunch',snack:'a cheap street food snack',dinner:'a top-rated dinner'}[meal]));
const Recognition=window.SpeechRecognition||window.webkitSpeechRecognition;
if(Recognition){
 $('mic').hidden=false;
 $('mic').onclick=()=>{
  const recognition=new Recognition();recognition.lang='en-IN';
  recognition.onstart=()=>notice('Listening…');
  recognition.onresult=e=>{$('input').value=e.results[0][0].transcript;notice('Check your request before sending.');$('input').focus()};
  recognition.onerror=()=>notice('Microphone unavailable. Type your request instead.');
  recognition.start();
 };
}
document.querySelectorAll('.close').forEach(b=>b.onclick=()=>b.closest('dialog').close());
for(const name of ['dairy','egg','gluten','peanut','shellfish','soy','tree_nut']){
 const label=add($('allergens'),'label');
 const box=add(label,'input');box.type='checkbox';box.name='allergens';box.value=name;
 label.append(name.replace('_',' '));
}
document.querySelectorAll('[data-open]').forEach(b=>b.onclick=()=>{
 if(!state)return;
 const form=$('profile');
 for(const input of form.elements){
  if(input.type==='checkbox')input.checked=state.profile.allergens.includes(input.value);
  else if(input.name)input.value=state.profile[input.name]??'';
 }
 form.querySelector('p').textContent='';$('prefs').showModal();
});
$('profile').elements.city.onchange=()=>{
 for(const name of ['lat','lng'])$('profile').elements[name].value='';
};
$('profile').onsubmit=async e=>{
 e.preventDefault();const data=new FormData(e.target);
 const p=Object.fromEntries(data);p.allergens=data.getAll('allergens');p.lat=p.lat||null;p.lng=p.lng||null;
 try{
  state=await api('profile',p,'PUT');render();disableActions();$('prefs').close();notice('Preferences saved.');
 }catch(error){e.target.querySelector('p').textContent=error.message}
};
function mode(create){
 signup=create;
 $('at').textContent=state.email||(signup?'Create an account':'Sign in');
 $('credentials').hidden=!!state.email;$('logout').hidden=!state.email;
 $('credentials').querySelector('p').textContent='';
 $('login').textContent=signup?'Create account':'Sign in';
 $('switch').textContent=signup?'Already registered? Sign in':'Create an account';
}
$('account').onclick=()=>{if(state){mode(false);$('auth').showModal()}};
$('switch').onclick=()=>mode(!signup);
$('credentials').onsubmit=async e=>{
 e.preventDefault();
 try{
  const data=Object.fromEntries(new FormData(e.target));
  if(signup)data.profile=state.profile;
  const result=await api(signup?'signup':'login',data);
  setSession(result.token);switchScope('');
 }catch(error){e.target.querySelector('p').textContent=error.message}
};
$('logout').onclick=async()=>{try{await api('logout',{});forgetSession()}catch(error){notice(error.message)}};
function historyList(){
 const root=$('history');root.replaceChildren();
 if(!state.orders.length)add(root,'small','Your orders will appear here.');
 for(const order of state.orders){
  const line=add(root,'div','','line');
  add(line,'strong',order.items[0].restaurant+' · '+money(order.total));
  add(line,'small','#'+order.order_id+' · '+new Date(order.created*1000).toLocaleString('en-IN'));
  add(line,'small',order.items.map(i=>`${i.quantity} × ${i.name}`).join(', '));
   add(line,'div',statusLabel(order.status));
   if(order.delivery_partner)add(line,'small',`Partner: ${order.delivery_partner.name} · ${order.delivery_partner.vehicle} · ★ ${order.delivery_partner.rating}`);
   if(order.delivery_instructions)add(line,'small',`Instructions: ${order.delivery_instructions}`);
   const row=add(line,'div','','row');
   button(row,'Track',()=>{$('past').close();showDelivery(order)});
  button(row,'Reorder',()=>{$('past').close();ask('Reorder '+order.order_id)});
  if(['PLACED','ACCEPTED','PREPARING'].includes(order.status)){
   const cancel=button(row,'Cancel order',()=>{
    cancel.textContent='Confirm cancellation';
    cancel.onclick=()=>{$('past').close();ask('Cancel '+order.order_id)};
   });
  }
 }
}
$('orders').onclick=()=>{if(state){historyList();$('past').showModal()}};
$('favourites').onclick=()=>{$('past').close();ask('Show my favourites')};
async function watch(){
 try{
  await stream('events',undefined,data=>{
   if(data.revoked){forgetSession();return}
   if(data.removed){switchScope('');return}
   if(data.revision<state.revision)return;
   if(!busy && data.revision!==state.revision)disableActions();
   for(const order of data.orders){
    const before=state.orders.find(o=>o.order_id===order.order_id);
    if(before && before.status!==order.status){
     const message=`#${order.order_id} · ${order.status.replaceAll('_',' ')}`;
     add($('messages'),'div',message,'answer');bottom();
     if($('conversation').hidden)notice(message);
    }
   }
    data.orders=mergeOrders(data.orders);Object.assign(state,data);render();if($('past').open)historyList();
   if($('notice').textContent.startsWith('Reconnecting'))notice('');
  });
 }catch(error){notice('Reconnecting to order updates…')}
 setTimeout(watch,2000);
}
async function init(){
 try{
  if(token){
   try{state=await api('state')}catch(error){if(!error.message.includes('sign in again'))throw error}
  }
  if(!state){
   token=(await api('eval/token',{})).token;
   setSession(token);state=await api('state');
  }
   sessionStorage.setItem('twiggy',token);render();notice('');$('send').disabled=false;watch();
   if(sessionStorage.getItem('openGroup')){sessionStorage.removeItem('openGroup');openGroup()}
 }catch(error){notice(error.message+' Refresh to retry.')}
}
async function refreshState(){
 try{state=await api('state');render()}catch(error){notice(error.message)}
}
window.addEventListener('DOMContentLoaded',init);
// The drawer is a navigation surface, not a second source of account state.
$('menu').onclick=openNavigation;$('sidebarClose').onclick=closeSidebar;
document.querySelectorAll('[data-nav]').forEach(item=>item.onclick=()=>{
 const action=item.dataset.nav;closeSidebar();
 if(action==='home')showChat(false);
 if(action==='tracking'){
  const live=state?.orders?.find(order=>!['CANCELLED','DELIVERED'].includes(order.status));
  if(live)showDelivery(live);else $('orders').click();
 }
 if(action==='orders')$('orders').click();
 if(action==='account'){mode(false);$('auth').showModal()}
 if(action==='preferences'){$('[data-open="prefs"]').click()}
 if(action==='workspaces')$('spaces').click();
 if(action==='order-together'){
  if(scope)showWorkspaceOrder();else $('spaces').click();
 }
 if(action==='sound'){updateSoundUI();$('sound').showModal()}
 if(action==='help')$('help').showModal();
});
document.querySelectorAll('[data-sound-mode]').forEach(button=>button.onclick=()=>chooseSoundMode(button.dataset.soundMode));
$('soundPlay').onclick=toggleSound;$('soundVolume').oninput=e=>setSoundVolume(e.target.value);updateSoundUI();
