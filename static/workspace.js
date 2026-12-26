function renderWorkspace(){
  const w=state.workspace;
  $('spaceName').textContent=scope?w.name:'Workspaces';
  const board=$('board');board.hidden=!scope;board.replaceChildren();
  if(scope){
   if(w.basket?.items?.length){
    const order=add(board,'div','','workspace-order-card');
    const top=add(order,'div','','row');add(top,'h2','Order together');
    button(top,'Open split bill',showWorkspaceOrder,'text push');
    add(order,'small',`${w.basket.items.length} shared picks · ${money(w.basket.total)} total`);
    for(const item of w.basket.items){
     const line=add(order,'div','','line');
     add(line,'strong',`${item.quantity} × ${item.name}`);
     add(line,'small',`${item.member_email} · ${money(item.subtotal)}`);
    }
   }
   add(board,'h2','Shared picks');
  if(!w.shared.length)add(board,'small','Share a dish from your cart. Members see picks that fit their preferences.');
  for(const dish of w.shared){
   const line=add(board,'div','','line');
   add(line,'strong',dish.name);add(line,'small',dish.restaurant+' · '+money(dish.price));
   const row=add(line,'div','','row');
   button(row,'Add to cart',()=>mutateCart({dish_id:dish.id}));
   if(w.owner)button(row,'Unshare',()=>shareDish(dish.id,true),'text');
  }
 }
 const live=state.orders.filter(o=>!['CANCELLED','DELIVERED'].includes(o.status));
 const panel=$('tracking');panel.hidden=!live.length;panel.replaceChildren();
 if(live.length){
  const top=add(panel,'div','','row');add(top,'h2','Live orders');
  button(top,'Manage',()=>$('orders').click(),'text push');
  for(const order of live){
   const line=add(panel,'div','','line');
   add(line,'strong',order.items[0].restaurant+' · '+money(order.total));
    add(line,'small','#'+order.order_id+' · '+statusLabel(order.status));
    if(order.delivery_partner)add(line,'small',`${order.delivery_partner.name} · ${order.delivery_partner.vehicle}`);
     const bar=add(line,'progress');bar.max=5;
    bar.value=['PLACED','ACCEPTED','PREPARING','OUT_FOR_DELIVERY'].indexOf(order.status)+1;
    bar.ariaLabel=order.status;
    const actions=add(line,'div','','row delivery-actions');
    button(actions,'Open live map',()=>showDelivery(order),'primary');
  }
 }
}
function showWorkspaceOrder(){
 const body=$('workspaceOrderBody');body.replaceChildren();
 if(!scope){add(body,'p','Switch to a workspace to build a shared order.');$('workspaceOrder').showModal();return}
 const basket=state.workspace.basket;
 if(!basket?.items?.length){
  add(body,'p','Share dishes from your workspace cart to start ordering together.');
  add(body,'small','Everyone keeps a private cart; only shared picks enter the common basket.');
  $('workspaceOrder').showModal();return;
 }
 add(body,'small',`${basket.items.length} shared picks · ${money(basket.total)} total`);
 for(const item of basket.items){
  const line=add(body,'div','','line');
  add(line,'strong',`${item.quantity} × ${item.name}`);
  add(line,'small',`${item.member_email} · ${money(item.subtotal)}`);
 }
 const split=add(body,'div','','workspace-split');add(split,'strong','Split estimate');
 for(const member of basket.members.filter(item=>item.subtotal)){
  const row=add(split,'div','','row');add(row,'span',member.email);add(row,'strong',money(member.subtotal),'push');
 }
 add(body,'small','The workspace owner places one reviewed order. This split is a transparent estimate; no payment is collected.');
 if(state.workspace.owner){
  const feedback=add(body,'p','','workspace-order-feedback');
  const review=button(body,'Add shared items and review bill',async()=>{
   review.disabled=true;feedback.textContent='Adding shared items…';
   try{
    const result=await api('workspaces/order',{});
    state.cart=result.cart;state.revision=result.cart.revision;render();disableActions();$('workspaceOrder').close();await ask('Review cart');
   }catch(error){feedback.textContent=error.message;review.disabled=false}
  },'primary');
 }
 $('workspaceOrder').showModal();
}
async function shareDish(dish_id,remove=false){
 try{await api('workspaces/share',{dish_id,remove});await refreshState()}
 catch(error){$('cartMessage').textContent=error.message}
}
function showTeams(){
 if(!state)return;
 const w=state.workspace;
 const list=$('spaceList'),manage=$('management');
 list.replaceChildren();manage.replaceChildren();$('teamError').textContent='';
 for(const item of [{id:'',name:'Personal'},...state.workspaces]){
  const active=item.id===scope;
  const b=button(list,item.name,()=>switchScope(item.id),active?'soft':'outline');
  if(active){b.setAttribute('aria-current','true');add(b,'span','Current','tag')}
 }
 $('joinSpace').hidden=$('newSpace').hidden=!state.email;
 if(!state.email)button(manage,'Sign in to create or join',()=>{$('teams').close();$('account').click()},'primary');
  if(w.owner){
   if(w.basket?.items?.length)button(manage,'Review shared order',showWorkspaceOrder,'primary');
   add(manage,'strong','Members');
  for(const member of w.members){
   const line=add(manage,'div','','row line');add(line,'span',member.email);
   if(member.owner)add(line,'small','Owner','push');
   else {
    const remove=button(line,'Remove',()=>{
     remove.textContent='Confirm removal';
     remove.onclick=async()=>{
      try{await api('workspaces/remove',{member:member.id});await refreshState();showTeams()}
      catch(error){$('teamError').textContent=error.message}
     };
    },'text push');
   }
  }
  const invite=button(manage,'Create invite code',async()=>{
   try{
    invite.disabled=true;
    const data=await api('workspaces/invite',{});
    const field=add(manage,'input');field.value=data.code;field.readOnly=true;field.ariaLabel='Invite code';
    field.select();add(manage,'small','Copy this single-use code. It expires in one hour.');
    invite.remove();
   }catch(error){invite.disabled=false;$('teamError').textContent=error.message}
  });
 }
 if(!$('teams').open)$('teams').showModal();
}
$('spaces').onclick=showTeams;
for(const [id,path] of [['newSpace','workspaces'],['joinSpace','workspaces/join']]){
 $(id).onsubmit=async e=>{
  e.preventDefault();const submit=e.target.querySelector('button');submit.disabled=true;
  try{const team=await api(path,Object.fromEntries(new FormData(e.target)));switchScope(team.id)}
  catch(error){$('teamError').textContent=error.message;submit.disabled=false}
 };
}

// Only the fragment contains the invitation. Do not send it with a page request.
function receiveInvite(){
 const match=/^#group=([a-zA-Z0-9_-]{43})$/.exec(location.hash);
 if(!match)return;
 sessionStorage.setItem('groupCode',match[1]);
 window.history.replaceState(null,'',location.pathname);
 if(state)openGroup();else sessionStorage.setItem('openGroup','1');
}
receiveInvite();
window.addEventListener('hashchange',receiveInvite);
$('groupOpen').onclick=()=>openGroup();
async function openGroup(action='view',version=null,revision=state.revision){
 const dialog=$('group'),box=$('groupBody'),error=$('groupError');
 if(!dialog.open)dialog.showModal();
 let code=sessionStorage.getItem('groupCode');
 box.replaceChildren();error.textContent='';
 if(scope||!state.email){
  add(box,'p','Use a personal account to order with friends. Only items you choose to share are visible.');
  button(box,scope?'Switch to personal':'Sign in to continue',()=>{
   dialog.close();sessionStorage.setItem('openGroup','1');
   if(scope)switchScope('');else $('account').click();
  },'primary');return;
 }
 if(!code&&action==='view'){
  add(box,'p','Send a link to friends in your city. They can share items for one hour. You review the final bill and confirm the order.');
  add(box,'small','Creating a new link closes any earlier group you hosted.');
  button(box,'Create group link',()=>openGroup('start'),'primary');return;
 }
 try{
  if(action==='start'){
   code=(await api('groups/start',{})).code;
   sessionStorage.setItem('groupCode',code);action='view';
  }
  const draft=await api('groups',{code,action,version,revision});
  if(draft.closed){
   sessionStorage.removeItem('groupCode');dialog.close();
   if(action==='import'){await refreshState();disableActions();await ask('Review cart')}
   else notice('Group link closed.');
   return;
  }
  const v=draft.version,rev=state.revision;
  const act=name=>openGroup(name,v,rev);
  const caption=add(box,'div','','row');add(caption,'strong',draft.city);add(caption,'span','Until '+new Date(draft.expires*1000).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'}),'tag');
  button(caption,'Refresh',()=>openGroup(),'text push');
  if(draft.owner){
   add(box,'p','Send this link to your friends. Their items will be added to your cart only when you review the group order.');
   const row=add(box,'div','','row'),field=add(row,'input');field.readOnly=true;field.ariaLabel='Group link';field.value=location.origin+'/#group='+code;
   const copy=button(row,'Copy link',async()=>{
    try{await navigator.clipboard.writeText(field.value);copy.textContent='Copied'}catch{field.select();error.textContent='Select and copy the link above.'}
   },'outline');
  }else add(box,'p','Choose dishes in your personal cart, then share a copy here. Everyone with the link sees shared items. Only the host checks out.');
  if(!draft.items.length)add(box,'small','No shared items yet.');
  for(const item of draft.items){
   const line=add(box,'div','','line');add(line,'strong',`${item.quantity} × ${item.name} · ${money(item.quantity*item.price)}`);
   if(item.mine)add(line,'small',`Your contribution: ${item.mine}`);
  }
  if(draft.items.length)add(box,'strong','Shared subtotal: '+money(draft.total));
  if(draft.owner){
   if(draft.items.length)button(box,'Add group items and review',()=>act('import'),'primary');
   const close=button(box,'Close group link',()=>{close.textContent='Confirm close';close.onclick=()=>act('close')},'text');
  }else{
   const shared=draft.items.some(i=>i.mine);
   if(state.cart.items.length){
    add(box,'small','Your cart: '+state.cart.items.map(i=>`${i.quantity} × ${i.name}`).join(', '));
    button(box,(shared?'Replace my items':'Share my items')+' · '+money(state.cart.total),()=>act('share'),'primary');
   }
   button(box,'Choose dishes',()=>{dialog.close();$('browse').click()},'outline');
   if(shared)button(box,'Withdraw my items',()=>act('withdraw'),'text');
   else button(box,'Leave group',()=>{sessionStorage.removeItem('groupCode');dialog.close()},'text');
  }
 }catch(e){
  error.textContent=e.message;
  button(box,'Refresh',()=>openGroup(),'outline');
  button(box,'Forget link',()=>{sessionStorage.removeItem('groupCode');dialog.close()},'text');
 }
}

const selected=new Map();
let pageIndex=0,searchId=0,kitchen='',menuTimer;
function updateSelection(){
 let qty=0,total=0;
 for(const {item,count} of selected.values()){qty+=count;total+=item.price*count}
 const over=state.cart.total+total-state.cart.budget;
 $('addSelection').disabled=!qty||over>0||busy;
 $('addSelection').textContent=qty?`Add ${qty} · ${money(total)}`:'Add to cart';
 $('resetSelection').disabled=!qty;
 $('menuError').textContent=over>0?`${money(over)} over budget including your cart. Reduce servings or edit preferences.`:'';
}
function menuRow(item){
 const line=add($('listings'),'div','','line menuItem');
 const info=add(line,'div');
 add(info,'strong',`${item.name} · ${money(item.price)}`);
 const restaurant=button(info,item.restaurant,()=>{
  kitchen=item.restaurant_id;$('query').value='';$('cuisine').value='';loadMenu();
 },'text');
 restaurant.title='View this restaurant’s menu';
 add(info,'small',`${item.veg_type} · ${item.eta_minutes} min · ★ ${item.rating} · Spice ${item.spice_level}/5`);
 add(info,'small',item.allergens.length?'Contains '+item.allergens.join(', ').replaceAll('_',' '):'No listed allergens');
 const row=add(line,'div','','row');
 const minus=button(row,'−',()=>adjust(-1));minus.ariaLabel='Remove one '+item.name;
 const count=add(row,'strong');
 const plus=button(row,'+',()=>adjust(1));plus.ariaLabel='Select '+item.name;
 function adjust(diff){
  const qty=(selected.get(item.id)?.count||0)+diff;
  if(qty)selected.set(item.id,{item,count:qty});else selected.delete(item.id);
  minus.disabled=!qty;plus.disabled=qty===99;count.textContent=qty;updateSelection();
 }
 adjust(0);
}
async function loadMenu(index=0){
 clearTimeout(menuTimer);
 const id=++searchId;
 pageIndex=index;
 $('listings').replaceChildren();$('menuInfo').textContent='Checking nearby kitchens…';
 $('next').disabled=$('prev').disabled=true;
 $('allKitchens').hidden=!kitchen;
  const filters={query:$('query').value.trim(),sort:$('sort').value,cuisine:$('cuisine').value,limit:13,offset:index*12,restaurant_id:kitchen||null};
  if($('priceLimit').value)filters.max_price=Number($('priceLimit').value);
  if($('etaLimit').value)filters.max_eta=Number($('etaLimit').value);
 try{
  const result=await api('tools/search_restaurants',filters);
  if(id!==searchId)return;
  const corrected=Object.entries(result.corrections||{}).map(([a,b])=>`${a} → ${b}`).join(', ');
  $('menuInfo').textContent=result.matches.length?(corrected||`${state.profile.city} · Filtered by your preferences`):`No matches in ${state.profile.city}. Your diet and allergy filters stay on.`;
  if(!result.matches.length)button($('listings'),'Clear search filters',()=>{kitchen='';$('searchForm').reset();loadMenu()},'soft');
  $('prev').disabled=index===0;$('next').disabled=result.matches.length<=12;
  $('page').textContent=`Page ${index+1}`;
  result.matches.slice(0,12).forEach(menuRow);
  $('listings').scrollTop=0;
 }catch(error){if(id===searchId)$('menuInfo').textContent=error.message}
}
$('browse').onclick=()=>{
 if(!state||busy)return;
 kitchen='';selected.clear();$('searchForm').reset();updateSelection();$('catalog').showModal();loadMenu();
};
$('searchForm').onsubmit=e=>{e.preventDefault();loadMenu()};
$('query').oninput=()=>{clearTimeout(menuTimer);menuTimer=setTimeout(()=>loadMenu(),240)};
$('priceLimit').oninput=$('query').oninput;
$('sort').onchange=$('cuisine').onchange=$('etaLimit').onchange=()=>loadMenu();
$('prev').onclick=()=>loadMenu(pageIndex-1);
$('next').onclick=()=>loadMenu(pageIndex+1);
$('allKitchens').onclick=()=>{kitchen='';loadMenu()};
$('resetSelection').onclick=()=>{selected.clear();updateSelection();loadMenu(pageIndex)};
$('addSelection').onclick=async()=>{
 const items=Array.from(selected,([dish_id,{count}])=>({dish_id,quantity:count}));
 $('addSelection').disabled=true;
 if(await mutateCart({items})){
  $('catalog').close();await ask('Review cart');
 }else $('addSelection').disabled=false;
};
