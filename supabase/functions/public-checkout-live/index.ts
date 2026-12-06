import Stripe from "npm:stripe@22.0.0";
import {createClient} from "npm:@supabase/supabase-js@2.95.0";
const url=Deno.env.get("SUPABASE_URL")||"";
const service=Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")||"";
const key=Deno.env.get("STRIPE_LIVE_SECRET_KEY")||"";
const enabled=(key.startsWith("sk_live_")||key.startsWith("rk_live_"))&&(Deno.env.get("STRIPE_LIVE_WEBHOOK_SECRET")||"").startsWith("whsec_");
const partnerFallbackOrigin="https://ak-prime-inscription-partenaire.pale-dune-0242.chatgpt.site";
const partnerPageOrigins=new Set([partnerFallbackOrigin,"https://inscription.akprime.fr"]);
const allowed=new Set(["https://akprime.fr","https://www.akprime.fr",...partnerPageOrigins]);
const respond=(data:unknown,status=200,origin="https://akprime.fr")=>new Response(JSON.stringify(data),{status,headers:{"Content-Type":"application/json","Cache-Control":"no-store","Access-Control-Allow-Origin":origin,"Vary":"Origin","Access-Control-Allow-Headers":"authorization,apikey,content-type","Access-Control-Allow-Methods":"POST,OPTIONS"}});
const id=(a:unknown)=>typeof a==="string"?a:a&&typeof a==="object"&&"id"in a?String((a as {id:string}).id):null;
const partnerOffers=new Map([
 ["83a77c1acfc1a3c9678b2102c8097fa4c7f8fa07e83089fe97275027583016aa",
  {code:"performance_p1",title:"Performance P1 Classique",firstDay:"2026-12-20",monthlyCents:8000,baseCents:9900,marker:"p1_initial_paid",monthlyVisios:null}],
 ["38ced9e06fcb79f312d3f39375fa7c65c94d80d929733991dfa41d6f0918202c",
  {code:"mental_sportif",title:"Préparation mentale Sportif",firstDay:"2026-12-06",monthlyCents:10000,baseCents:19900,marker:"mental_sportif_initial_paid",monthlyVisios:2}],
]);
const te=new TextEncoder();
const hash=async(value:string)=>Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",te.encode(value)))).map(b=>b.toString(16).padStart(2,"0")).join("");
function parisNoonEpoch(day:string){
 const utcNoon=new Date(day+"T12:00:00Z");
 if(!Number.isFinite(utcNoon.getTime())||utcNoon.toISOString().slice(0,10)!==day)return null;
 const hh=Number(new Intl.DateTimeFormat("en-GB",{timeZone:"Europe/Paris",hour:"numeric",hourCycle:"h23"}).format(utcNoon));
 return Math.floor(utcNoon.getTime()/1000)-(hh-12)*3600;
}
function addCalendarMonth(day:string){
 const date=new Date(day+"T12:00:00Z");
 if(!Number.isFinite(date.getTime())||date.toISOString().slice(0,10)!==day)return null;
 const originalDay=date.getUTCDate();
 date.setUTCDate(1);
 date.setUTCMonth(date.getUTCMonth()+1);
 const daysInMonth=new Date(Date.UTC(date.getUTCFullYear(),date.getUTCMonth()+1,0)).getUTCDate();
 date.setUTCDate(Math.min(originalDay,daysInMonth));
 return date.toISOString().slice(0,10);
}
Deno.serve(async req=>{
 const origin=req.headers.get("origin")||"";
 const cors=allowed.has(origin)?origin:"https://akprime.fr";
 if(req.method==="OPTIONS")return respond({},200,cors);
 if(req.method!=="POST"||(origin&&!allowed.has(origin)))return respond({error:"Access denied"},403,cors);
 if(!enabled||!url||!service)return respond({error:"Le paiement en production n'est pas encore ouvert."},503,cors);
 let x:any;
 try{x=await req.json();if(!x||typeof x!=="object"||Array.isArray(x))throw Error();}catch{return respond({error:"Invalid payload"},400,cors)}
 const hasToken=typeof x.partnerToken==="string"&&x.partnerToken.length>0;
 const partner=hasToken&&/^[a-f0-9]{64}$/.test(x.partnerToken)?partnerOffers.get(await hash(x.partnerToken)):undefined;
 if((hasToken||partnerPageOrigins.has(origin))&&!partner)return respond({error:"Ce lien partenaire est invalide."},403,cors);
 if(partner&&x.partnerPaymentPlan!=="upfront_v2")
  return respond({error:"Actualise la page pour voir le tarif partenaire et le calendrier des prélèvements."},409,cors);
 if(x.action==="partner_quote"){
  if(!partner)return respond({error:"Ce lien partenaire est invalide."},403,cors);
  return respond({offerCode:partner.code,title:partner.title,monthlyCents:partner.monthlyCents,firstDay:partner.firstDay,durations:[3,6],monthlyVisios:partner.monthlyVisios},200,cors);
 }
 const name=String(x.fullName||"").trim(),email=String(x.email||"").trim().toLowerCase(),offer=String(x.offerCode||""),months=Number(x.duration),mode=String(x.paymentMode||"");
 const start=typeof x.startDate==="string"?x.startDate:null;
 if(name.length<3||name.length>160||!/^\S+@\S+\.\S+$/.test(email)||email.length>254||!["monthly","upfront"].includes(mode)||![3,6].includes(months)||!/^((performance_p[123])|(forme_(standard|renforce))|(mental_(particulier|sportif)))$/.test(offer)||x.acceptedTerms!==true||x.acceptedPrivacy!==true||x.healthConsent!==true||!x.cgvVersion||String(x.cgvVersion).length>100)return respond({error:"Informations ou consentements incomplets"},400,cors);
 if(start&&!/^\d{4}-\d{2}-\d{2}$/.test(start))return respond({error:"Date invalide"},400,cors);
 const today=partner?new Intl.DateTimeFormat("sv-SE",{timeZone:"Europe/Paris"}).format(new Date()):new Date().toISOString().slice(0,10);
 if(start){const delta=(Date.parse(start+"T12:00:00Z")-Date.parse(today+"T12:00:00Z"))/86400000;if(!Number.isFinite(delta)||delta<0||delta>120||(delta<14&&x.earlyStart!==true))return respond({error:"Date de début ou consentement de démarrage anticipé invalide"},400,cors)}
 const secondPaymentDay=partner&&start?addCalendarMonth(start):null;
 const trialEnd=secondPaymentDay?parisNoonEpoch(secondPaymentDay):null;
 if(partner&&(offer!==partner.code||mode!=="monthly"||!start||start<partner.firstDay||
    trialEnd===null))
  return respond({error:"Date de démarrage non disponible pour ce lien partenaire."},400,cors);
 const admin=createClient(url,service,{auth:{persistSession:false,autoRefreshToken:false}});
 // Ne jamais encaisser avant validation de la RC Pro et de la médiation.
 const launch=await admin.from("akp_launch_control")
   .select("insurance_verified,mediation_verified").eq("singleton",true).maybeSingle();
 if(launch.error||!launch.data||launch.data.insurance_verified!==true||launch.data.mediation_verified!==true)
   return respond({error:"Les souscriptions seront ouvertes prochainement. Aucun paiement n'a été effectué."},503,cors);
 const ip=req.headers.get("cf-connecting-ip")||req.headers.get("x-forwarded-for")?.split(",")[0]||"unknown";
 const limit=await admin.rpc("reserve_stripe_live_checkout",{p_key_hash:await hash(ip+"|"+email)});
 if(limit.error){
  console.error("Live checkout rate-limit database error",limit.error.code||"unknown");
  return respond({error:"Le contrôle du paiement rencontre une erreur technique. Réessaie dans quelques instants ; aucun débit n’a été effectué."},503,cors);
 }
 if(limit.data!==true)return respond({error:"Trop de tentatives de paiement pour cette adresse e-mail sur une courte période. Réessaie dans un moment ; aucun débit n’a été effectué."},429,cors);
 const quote=await admin.rpc("quote_offer",{p_offer_code:offer,p_commitment_months:months,p_payment_mode:mode});
 const q=Array.isArray(quote.data)?quote.data[0]:quote.data;
 if(quote.error||!q||q.currency!=="eur"||q.monthly_equivalent_cents<=0||q.total_cents<=0)return respond({error:"Tarif indisponible"},503,cors);
 const monthlyCents=partner?.monthlyCents??q.monthly_equivalent_cents;
 const totalCents=partner?partner.monthlyCents*months:q.total_cents;
 const amount=mode==="monthly"?monthlyCents:totalCents;
 if(partner){
  const existing=await admin.from("clients").select("id").eq("email",email).limit(1);
  if(existing.error)return respond({error:"Impossible de vérifier ton accès AK PRIME."},503,cors);
  if(existing.data?.length)return respond({error:"Cette adresse possède déjà un dossier AK PRIME. Contacte ton coach pour rattacher l’offre partenaire."},409,cors);
 }

 try{
  const stripe=new Stripe(key);
  const lookup=partner?"akp_"+partner.code+"_3_monthly":"akp_"+offer+"_"+months+"_"+mode;
  const lookupKeys=offer==="performance_p2" ? [lookup,"akp_performance_p2_v2_"+months+"_"+mode] : [lookup];
  const prices=await stripe.prices.list({lookup_keys:lookupKeys,active:true,limit:lookupKeys.length});
  const price=prices.data.find(candidate=>candidate.livemode===true&&lookupKeys.includes(candidate.lookup_key||"")&&
    candidate.currency==="eur"&&candidate.unit_amount===(partner?.baseCents??amount)&&
    (mode==="monthly" ? candidate.recurring?.interval==="month"&&candidate.recurring.interval_count===1 : !candidate.recurring));
  if(!price)return respond({error:"Tarif Stripe incohérent, commande bloquée"},503,cors);
  // Chaque nouvelle facture doit conserver les coordonnées légales du vendeur.
  const billing=await admin.from("billing_settings")
    .select("legal_name,legal_address,siren,siret,vat_exempt,vat_mention")
    .limit(1).maybeSingle();
  const b=billing.data;
  if(billing.error||!b||!b.legal_name?.trim()||!b.legal_address?.trim()||
     !/^\d{9}$/.test(String(b.siren||"").replace(/\s/g,""))||
     !/^\d{14}$/.test(String(b.siret||"").replace(/\s/g,""))||
     b.vat_exempt!==true||!b.vat_mention?.trim())
    return respond({error:"Identité de facturation à vérifier avant la vente"},503,cors);
  const legalName=/\bEI\b|entrepreneur individuel/i.test(b.legal_name)
    ?b.legal_name.trim():b.legal_name.trim()+" EI";
  const legalFooter=[
    legalName, String(b.legal_address).trim(),
    "SIREN "+String(b.siren).replace(/\s/g,""),
    "SIRET "+String(b.siret).replace(/\s/g,""),
    String(b.vat_mention).trim(),
    "Prestations de services à distance",
    "contact@akprime.fr"
  ].join(" | ").slice(0,500);
  const legalFields=[
    {name:"SIREN",value:String(b.siren).replace(/\s/g,"")},
    {name:"SIRET",value:String(b.siret).replace(/\s/g,"")}
  ];
  const stamp=new Date().toISOString();
  const inserted=await admin.from("stripe_live_checkout_orders").insert({offer_code:offer,commitment_months:months,payment_mode:mode,full_name:name,email,monthly_cents:monthlyCents,total_cents:totalCents,requested_start_date:start,early_start_at:x.earlyStart?stamp:null,accepted_terms_at:stamp,privacy_accepted_at:stamp,health_consent_at:stamp,cgv_version:String(x.cgvVersion),status:"pending",...(partner?.monthlyVisios?{partner_monthly_visios:partner.monthlyVisios}:{})}).select("id").single();
  if(inserted.error||!inserted.data)throw Error("Cannot save order");
  const orderId=inserted.data.id;
  const customer=await stripe.customers.create({email,name,preferred_locales:["fr"],invoice_settings:{footer:legalFooter,custom_fields:legalFields},metadata:{akprime_live_order_id:orderId}},{idempotencyKey:"akp-live-customer-"+orderId});
  if(!customer.livemode)throw Error("Wrong Stripe environment");
  const partnerReturn=partnerPageOrigins.has(origin)?origin+"/":"https://akprime.fr/partenaire/";
  const session=await stripe.checkout.sessions.create({
   mode:mode==="monthly"?"subscription":"payment",customer:customer.id,
   ...(partner?{payment_method_collection:"always" as const,custom_text:{submit:{message:"Les "+partner.monthlyCents/100+" € réglés aujourd’hui couvrent la première mensualité. Le deuxième prélèvement est prévu le "+secondPaymentDay+"."}}}:{}),
   client_reference_id:orderId,billing_address_collection:"required",customer_update:{address:"auto",name:"auto"},locale:"fr",
   success_url:partner?partnerReturn+"?inscription=confirmee":"https://akprime.fr/?akp_live_return=success&session_id={CHECKOUT_SESSION_ID}",
   cancel_url:partner?partnerReturn:"https://akprime.fr/?akp_live_return=cancel",
   line_items:partner?[
    {quantity:1,price_data:{product:id(price.product)!,currency:"eur",unit_amount:amount,recurring:{interval:"month"}}},
    {quantity:1,price_data:{product:id(price.product)!,currency:"eur",unit_amount:amount}},
   ]:[{price:price.id,quantity:1}],
   metadata:{akprime_live_order_id:orderId,environment:"live",...(partner?{akprime_partner:partner.marker}:{})},
   ...(mode==="monthly"?{subscription_data:{metadata:{akprime_live_order_id:orderId,...(partner?{akprime_partner:partner.marker}:{})},...(trialEnd===null?{}:{trial_end:trialEnd,trial_settings:{end_behavior:{missing_payment_method:"cancel" as const}}})}}:{invoice_creation:{enabled:true,invoice_data:{description:"AK PRIME — "+offer+" — "+months+" mois",footer:legalFooter,custom_fields:legalFields}}})
  },{idempotencyKey:"akp-live-checkout-"+orderId});
  if(!session.id.startsWith("cs_live_")||!session.url)return respond({error:"Session Stripe invalide"},503,cors);
  await admin.from("stripe_live_checkout_orders").update({status:"checkout_created",stripe_session_id:session.id,stripe_customer_id:customer.id,updated_at:new Date().toISOString()}).eq("id",orderId);
  return respond({url:session.url,mode:"live"},200,cors);
 }catch(err){console.error("Live checkout initialization failed",String(err).slice(0,150));return respond({error:"Impossible de préparer le paiement. Aucun débit effectué."},503,cors)}
});