/* AK PRIME — Questionnaire compact et préparation initiale des visios.
 * Les réponses et annotations sont privées au coach. Rien n'est dupliqué.
 */
(function(){
 'use strict';
 const css=[
 '.akQHeader{display:flex;justify-content:space-between;align-items:start;gap:12px;flex-wrap:wrap}',
 '.akQTwoColumns{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(290px,.75fr);gap:14px;align-items:start}',
 '.akQGroup{margin:0 0 9px;padding:12px 15px}',
 '.akQGroup>summary{cursor:pointer;font-weight:800;font-size:14px;list-style:revert}',
 '.akQGroup>summary small{font-weight:500;color:#667785;margin-left:6px}',
 '.akQGroup[open]>summary{margin-bottom:11px}',
 '.akQuestion{border:1px solid #dce5ee;border-radius:11px;margin:8px 0;background:#fbfcfe}',
 '.akQuestion>summary{cursor:pointer;padding:11px 12px;display:flex;gap:7px;justify-content:space-between;align-items:center}',
 '.akQuestion>summary strong{font-size:13px;line-height:1.4;overflow-wrap:anywhere}',
 '.akQuestion[open]>summary{border-bottom:1px solid #e7ecf1}',
 '.akQAnswer{padding:13px;font-size:13px;overflow-wrap:anywhere}',
 '.akQAnswerText{white-space:pre-wrap;background:#fff;border:1px solid #e4eaf0;border-radius:8px;padding:10px;margin:8px 0 12px}',
 '.akQQuestionInput{margin-top:10px}',
 '.akQQuestionInput textarea{width:100%;min-height:100px;resize:vertical;margin-top:6px}',
 '.akQSide{position:sticky;top:12px}',
 '.akQFlag{border:1px solid #e1e8ef;background:#fcfdff;border-radius:10px;padding:11px;margin:8px 0}',
 '.akQFlag .link{display:block;text-align:left;white-space:normal}',
 '.akQSmall{font-size:12px;color:#5b6f80;margin:5px 0}',
 '.akQPrivate{margin-top:14px}.akQPrivate summary{cursor:pointer;font-weight:750}',
 '@media(max-width:920px){.akQTwoColumns{grid-template-columns:1fr}.akQSide{position:static}}'
 ].join('\n');
 const style=document.createElement('style');style.textContent=css;document.head.appendChild(style);
 const groups=[
  ['Nutrition',/nutrition|repas|apports?|calori|macros?|alimenta|p\d_nutrition|fs_renforce_food|fs_renforce_weight/],
  ['Sommeil & récupération',/sommeil|sleep|fatigue|récupération|recuperation|energy|énergie|wake/],
  ['Profil & coordonnées',/nom|pr[eé]nom|adresse|e.?mail|t[eé]l[eé]phone|naissance|contact|ville|profession/],
  ['Préparation mentale · Notes sur 10',/(?!)/],
  ['Préparation mentale · Difficultés & contexte',/(?!)/],
  ['Préparation mentale · Expérience & routines',/(?!)/],
  ['Pratique sportive',/club|structure|sport|niveau|poste|discipline|comp[eé]tition|entra[iî]nement|saison|[eé]quipe|experience|exp[eé]rience/],
  ['Objectifs & échéances',/objectif|motivation|projet|[eé]ch[eé]ance|date importante|attente|performance recherch[eé]e|preferred_start_date|d[eé]but d.accompagnement/],
  ['Disponibilités & matériel',/disponibilit|horaire|mat[eé]riel|installation|[eé]quipement|salle|organisation|fr[eé]quence|cr[eé]neau/],
  ['Santé & précautions',/blessure|douleur|g[eê]ne|sant[eé]|restriction|limitation|patholog|ant[eé]c[eé]dent|traitement|m[eé]decin|sommeil|fatigue|op[eé]ration|grossesse/],
  ['Consentement & informations',/consentement|confirmation|rgpd|autorisation|r[eè]gle|condition|donn[eé]es personnelles/]
 ];
 const norm=s=>String(s||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
 // Rubriques fixes par clé (prioritaires sur la détection par mots-clés),
 // pour que les échelles et les réponses mentales ne soient plus éparpillées.
 const KEY_GROUPS={
  lack_confidence:'Préparation mentale · Notes sur 10',focus_difficulty:'Préparation mentale · Notes sur 10',
  stress_emotions:'Préparation mentale · Notes sur 10',motivation_drop:'Préparation mentale · Notes sur 10',
  context:'Préparation mentale · Difficultés & contexte',difficult_situations:'Préparation mentale · Difficultés & contexte',
  duration:'Préparation mentale · Difficultés & contexte',impact:'Préparation mentale · Difficultés & contexte',
  other_mental_aspects:'Préparation mentale · Difficultés & contexte',
  mental_sport_event:'Préparation mentale · Difficultés & contexte',mental_private_context:'Préparation mentale · Difficultés & contexte',
  previous_mental_prep:'Préparation mentale · Expérience & routines',mental_private_tools:'Préparation mentale · Expérience & routines',
  mental_sport_prestart:'Préparation mentale · Expérience & routines',mental_sport_routine:'Préparation mentale · Expérience & routines',
  mental_private_practice:'Préparation mentale · Expérience & routines',
  health_professional:'Santé & précautions',
  main_goal:'Objectifs & échéances',goal_detail:'Objectifs & échéances',deadline:'Objectifs & échéances',
  expectations:'Objectifs & échéances',mental_sport_calendar:'Objectifs & échéances',
  other_info:'Autres réponses',consent:'Consentement & informations',
  ak_cgv_ack:'Consentement & informations',ak_privacy_ack:'Consentement & informations',ak_health_ack:'Consentement & informations',
  preferred_start_date:'Objectifs & échéances'
 };
 const KEY_ORDER=['lack_confidence','focus_difficulty','stress_emotions','motivation_drop',
  'context','difficult_situations','mental_sport_event','mental_private_context','duration','impact','other_mental_aspects',
  'previous_mental_prep','mental_private_tools','mental_sport_prestart','mental_sport_routine','mental_private_practice',
  'main_goal','goal_detail','deadline','mental_sport_calendar','expectations'];
 const keyRank=k=>{const i=KEY_ORDER.indexOf(k);return i<0?999:i;};
 const classify=(key,label)=>{
  if(KEY_GROUPS[key])return KEY_GROUPS[key];
  const t=norm(key+' '+label);
  for(const [name,re] of groups){if(re.test(t))return name;}
  return 'Autres réponses';
 };
 function displayAnswer(value){
  if(value==null||value==='')return 'Non renseigné';
  if(Array.isArray(value))return value.map(displayAnswer).join(' • ');
  if(value===true)return 'Oui';
  if(value===false)return 'Non';
  if(typeof value==='object')return Object.entries(value).map(([key,val])=>key+' : '+displayAnswer(val)).join('\n');
  return String(value);
 }
 const keys=c=>Object.keys(c.questionnaire||{});
 const selectedKeys=c=>keys(c).filter(key=>Boolean(c.deep?.[key]));
 function questionnaireMarkup(c){
  const byGroup=new Map(),qs=keys(c);
  for(const key of qs){
   const label=questionLabel(key)||key,name=classify(key,label);
   if(!byGroup.has(name))byGroup.set(name,[]);
   const shown=displayAnswer(c.questionnaire[key]);
   byGroup.get(name).push({key,label,value:name==='Préparation mentale · Notes sur 10'&&/^\d+$/.test(shown)?shown+' / 10':shown});
  }
  // Les cases cochées (consentements) passent toujours tout en bas.
  const order=[...groups.map(g=>g[0]).filter(n=>n!=='Consentement & informations'),'Autres réponses','Consentement & informations'];
  const cats=order.filter(name=>byGroup.has(name));
  for(const list of byGroup.values())list.sort((x,y)=>keyRank(x.key)-keyRank(y.key));
  const accordions=cats.map(group=>{
   const questions=byGroup.get(group);
   const count=questions.filter(x=>c.deep?.[x.key]).length;
   return '<details class="akQGroup card panel" data-group="'+esc(group)+'">'+
    '<summary>'+esc(group)+' <small>('+questions.length+' réponse'+(questions.length>1?'s':'')+
     (count?' · '+count+' à approfondir':'')+')</small></summary>'+
    questions.map(x=>{
     const chosen=Boolean(c.deep?.[x.key]),comment=c.focusComments?.[x.key]||'';
     return '<details class="akQuestion" data-question-key="'+esc(x.key)+'">'+
      '<summary><strong>'+esc(x.label)+'</strong>'+
      (chosen?'<span class="status amber akQChosen">À approfondir</span>':'<span class="muted tiny akQChosen">Voir la réponse</span>')+'</summary>'+
      '<div class="akQAnswer">'+
       '<span class="tiny muted">Réponse du client</span><div class="akQAnswerText">'+esc(x.value)+'</div>'+
       '<label class="check"><input class="deepCheck" type="checkbox" data-key="'+esc(x.key)+'" '+(chosen?'checked':'')+
       '> À approfondir en visio</label>'+
       '<div class="akQQuestionInput" '+(chosen?'':'hidden')+'>'+
        '<label class="tiny muted">Questions à poser / points à vérifier</label>'+
        '<textarea class="textarea akFocusInput" data-key="'+esc(x.key)+'" maxlength="6000" placeholder="Ex. Quelle fréquence ? Quels obstacles ? Quel objectif précis ?">'+esc(comment)+'</textarea>'+
        '<span class="akFocusStatus">Enregistrement en quittant le champ</span>'+
       '</div></div></details>';
    }).join('')+'</details>';
  }).join('');
  return '<div class="card panel" style="padding:16px">'+
   '<div class="akQHeader"><div><h3 style="margin:0">Questionnaire initial</h3>'+
   '<p class="muted tiny" style="margin:6px 0 12px">Ouvre uniquement la catégorie puis la question souhaitée. Les réponses restent identiques à celles du client.</p></div>'+
   '<span class="status blue">'+qs.length+' réponses</span></div>'+
   (accordions||'<p class="muted">Le client n’a pas encore rempli son questionnaire.</p>')+
   '</div>';
 }
 function flagsMarkup(c){
  const flagged=selectedKeys(c);
  if(!flagged.length)return '<p class="muted tiny">Aucune question cochée. Sélectionne « À approfondir en visio » dans le questionnaire.</p>';
  return flagged.map(key=>{
   const comment=String(c.focusComments?.[key]||'').trim();
   return '<div class="akQFlag"><strong>'+esc(questionLabel(key)||key)+'</strong>'+
    '<div class="akQSmall">'+(comment?'Questions préparées : '+esc(comment.slice(0,130))+
      (comment.length>130?'…':''):'Questions à rédiger')+'</div>'+
    '<button class="link akQJump" data-key="'+esc(key)+'">Ouvrir la réponse et les questions →</button></div>';
  }).join('');
 }
 function flaggedSide(c){
  const n=selectedKeys(c).length;
  return '<div class="card panel akQSide"><div class="akQHeader"><div>'+
   '<h3 style="margin:0">Points à approfondir</h3>'+
   '<p class="muted tiny" style="margin:6px 0">Clique sur un point pour écrire les questions directement sous la réponse.</p></div>'+
   '<span class="status amber akQCount">'+n+' point'+(n>1?'s':'')+'</span></div>'+
   '<div class="akQFlagList">'+flagsMarkup(c)+'</div>'+
   '<div style="margin-top:12px"><button class="btn primary small akFocusSave">Enregistrer les questions</button></div></div>';
 }
 function initialVisioNotes(c){
  return '<details class="card panel akQPrivate"><summary>Préparation de la visio initiale — synthèse et décisions</summary>'+
   '<p class="muted tiny" style="margin-top:12px">Les anciennes notes du dossier sont conservées et modifiables ici.</p>'+
   '<div class="field"><label>Notes et approfondissements de la visio initiale</label>'+
   '<textarea class="textarea workspaceDraft" data-field="visioNotes" rows="4">'+esc(c.visioNotes||'')+'</textarea></div>'+
   '<div class="field"><label>Décisions prises</label>'+
   '<textarea class="textarea workspaceDraft" data-field="decisions" rows="4">'+esc(c.decisions||'')+'</textarea></div>'+
   '<div class="field"><label>Informations nouvelles / notes privées</label>'+
   '<textarea class="textarea workspaceDraft" data-field="privateNote" rows="3">'+esc(c.privateNote||'')+'</textarea></div>'+
   '<button class="btn primary small saveWorkspaceNotes">Enregistrer les notes initiales</button></details>'+
   '<details class="card panel akQPrivate"><summary>Approfondissements propres à la formule '+esc(c.offer||'')+'</summary>'+
   '<div style="margin-top:12px">'+offerSpecificBlocks(c)+'</div></details>';
 }
 function questionnaireSection(c){
  const requested=/^\d{4}-\d{2}-\d{2}$/.test(c.questionnaire?.preferred_start_date||'')
    ?c.questionnaire.preferred_start_date:'';
  const startStatus=requested?
   '<div class="alert blue" style="margin-bottom:13px"><strong>Date de début souhaitée par le client : '+esc(fmtDate(requested))+'</strong>'+
   '<div class="tiny" style="margin-top:5px">Date indiquée dans le dossier : '+esc(c.start?fmtDate(c.start):'Non confirmée')+
   '. La demande du questionnaire ne modifie pas automatiquement le contrat ni les échéances. À confirmer avec le client.</div></div>':'';
  return startStatus+'<div class="card panel" style="margin-bottom:14px">'+
   '<div class="akQHeader"><div><h2 style="font-size:18px;margin:0">Préparation de la visio initiale</h2>'+
   '<p class="muted tiny" style="margin:6px 0 12px">Toutes les réponses et les questions à poser sont regroupées ici, en menus déroulants.</p></div>'+
   '<div class="row" style="gap:8px;flex-wrap:wrap"><span class="status blue">Privé coach</span>'+
   '<button type="button" class="btn ghost small akViewQuestionnaireAck" data-client="'+esc(c.id)+'">Confirmations légales</button></div></div>'+
   '<div class="akQTwoColumns">'+questionnaireMarkup(c)+flaggedSide(c)+'</div>'+
   initialVisioNotes(c)+'</div>';
 }
 const previousOnboarding=onboarding;
 onboarding=function(c){
  const root=document.createElement('div');
  root.innerHTML=previousOnboarding(c);
  // Toute la préparation est déjà dans « Visios & notes » :
  // aucun résumé ni doublon du questionnaire ne doit rester ici.
  const giant=root.querySelector('.akFocusGrid');
  if(giant){
   const other=giant.nextElementSibling;
   giant.remove();
   if(other&&other.classList.contains('grid2')&&other.textContent.includes('Informations nouvelles'))other.remove();
  }else{
   root.querySelector('.grid31')?.remove();
  }
  // Questionnaire rempli mais resté en brouillon (envoi client bloqué) :
  // le coach peut le valider lui-même pour que l'onboarding avance.
  if(c.questionnaireStatus==='draft'&&c.questionnaireResponseId&&Object.keys(c.questionnaire||{}).length&&
     ['owner','coach'].includes(authProfile?.role)){
   const box=document.createElement('div');
   box.className='alert';box.style.marginBottom='13px';
   box.innerHTML='<strong>Questionnaire rempli mais non envoyé par le client.</strong>'+
    '<div class="tiny" style="margin:4px 0 9px">Les réponses sont enregistrées. Valide-le si tu as tout ce qu’il te faut : l’onboarding passera à l’étape suivante.</div>'+
    '<button type="button" class="btn primary small akCoachValidateQuestionnaire" data-id="'+esc(c.questionnaireResponseId)+'">Valider le questionnaire reçu</button>';
   root.prepend(box);
  }
  return root.innerHTML;
 };
 document.addEventListener('click',async event=>{
  const btn=event.target.closest?.('.akCoachValidateQuestionnaire');
  if(!btn)return;
  event.preventDefault();
  if(!confirm('Valider ce questionnaire à la place du client ? Les réponses ne seront plus modifiables par le client.'))return;
  btn.disabled=true;
  const {error}=await supa.from('questionnaire_responses').update({status:'submitted'}).eq('id',btn.dataset.id);
  if(error){btn.disabled=false;return alert('Validation impossible : '+error.message);}
  await loadSupabaseData();render();toast('Questionnaire validé, onboarding mis à jour.');
 });
 const previousClientTab=clientTab;
 clientTab=function(c){
  const body=previousClientTab(c);
  if(state.tab!=='visio_notes')return body;
  return questionnaireSection(c)+body;
 };
 const oldBind=bind;
 bind=function(){
  oldBind();
  document.querySelectorAll('.deepCheck').forEach(check=>check.addEventListener('change',()=>{
   const question=check.closest('.akQuestion');
   if(question){
    const editor=question.querySelector('.akQQuestionInput'),badge=question.querySelector('.akQChosen');
    if(editor)editor.hidden=!check.checked;
    if(badge){
     badge.className=check.checked?'status amber akQChosen':'muted tiny akQChosen';
     badge.textContent=check.checked?'À approfondir':'Voir la réponse';
    }
   }
   const c=currentClient();
   if(!c)return;
   const flagList=document.querySelector('.akQFlagList');
   if(flagList)flagList.innerHTML=flagsMarkup(c);
   const count=document.querySelector('.akQCount'),n=selectedKeys(c).length;
   if(count)count.textContent=n+' point'+(n>1?'s':'');
  }));
 };
 document.addEventListener('click',event=>{
  const btn=event.target.closest?.('.akQJump');
  if(!btn)return;
  event.preventDefault();event.stopImmediatePropagation();
  const key=btn.dataset.key;
  const item=[...document.querySelectorAll('.akQuestion')].find(node=>node.dataset.questionKey===key);
  if(!item)return;
  const group=item.closest('.akQGroup');
  if(group)group.open=true;
  item.open=true;
  item.scrollIntoView({behavior:'smooth',block:'center'});
  item.querySelector('.akFocusInput')?.focus({preventScroll:true});
 },true);

 // Justificatifs datés et générés côté serveur. Le contrat de commande est
 // distinct de ces confirmations du questionnaire initial.
 document.addEventListener('click',async event=>{
  const button=event.target.closest?.('.akViewQuestionnaireAck');
  if(!button)return;
  event.preventDefault();
  const clientId=button.dataset.client;
  if(!clientId||!['owner','coach'].includes(authProfile?.role))return;
  button.disabled=true;
  try{
   const {data,error}=await supa.from('questionnaire_legal_acknowledgments')
    .select('id,client_id,response_id,accepted_by,questionnaire_type,offer_code,cgv_version,privacy_version,health_data_consent,acknowledged_at')
    .eq('client_id',clientId).order('acknowledged_at',{ascending:false}).limit(30);
   if(error)throw Error(error.message);
   const receipts=data||[];
   const rows=receipts.map(r=>'<div class="item" style="margin:8px 0"><strong>'+
    esc(fmtDateTime(r.acknowledged_at))+'</strong><div class="muted tiny">'+
    esc(r.offer_code)+' · CGV '+esc(r.cgv_version)+' · Confidentialité '+esc(r.privacy_version)+
    '</div><div class="muted tiny">Consentement explicite aux données sensibles : '+
    (r.health_data_consent?'Oui':'Non')+' · Référence : '+esc(r.id)+'</div></div>').join('');
   modal('Justificatifs du questionnaire initial',
    '<p class="muted tiny">Ces confirmations sont enregistrées automatiquement avec la date, le compte client et les versions des documents. Elles ne remplacent pas la preuve de commande ni le paiement.</p>'+
    (receipts.length?'<div class="list">'+rows+'</div>':
    '<div class="alert">Aucune confirmation enregistrée : le questionnaire initial de nouvelle génération n’a pas encore été soumis.</div>'),
    '<button class="btn ghost" id="akAckClose">Fermer</button>'+
    (receipts.length?'<button class="btn primary" id="akAckExport">Exporter les justificatifs (JSON)</button>':''));
   document.getElementById('akAckClose').onclick=closeModal;
   document.getElementById('akAckExport')?.addEventListener('click',()=>{
    const payload={exported_at:new Date().toISOString(),client_id:clientId,
      purpose:'AK PRIME - confirmations questionnaire initial',receipts};
    const blob=new Blob([JSON.stringify(payload,null,2)],{type:'application/json'});
    const url=URL.createObjectURL(blob),link=document.createElement('a');
    link.href=url;link.download='akprime-consentements-questionnaire-'+clientId.slice(0,8)+'.json';
    document.body.appendChild(link);link.click();link.remove();
    setTimeout(()=>URL.revokeObjectURL(url),500);
   });
  }catch(error){alert('Lecture des confirmations impossible : '+(error?.message||'Erreur inconnue'));}
  finally{if(button.isConnected)button.disabled=false;}
 },true);
 window.AKP_QUESTIONNAIRE_UX_READY=true;
})();