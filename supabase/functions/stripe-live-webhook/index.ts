import Stripe from "npm:stripe@22.0.0";
import {createClient} from "npm:@supabase/supabase-js@2.95.0";
const key=Deno.env.get("STRIPE_LIVE_SECRET_KEY")||"",whsec=Deno.env.get("STRIPE_LIVE_WEBHOOK_SECRET")||"",url=Deno.env.get("SUPABASE_URL")||"",service=Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")||"";
const reply=(n:number,msg:string)=>new Response(msg,{status:n,headers:{"Content-Type":"text/plain","Cache-Control":"no-store"}});
const ident=(x:any):string|null=>typeof x==="string"?x:x?.id||null;
Deno.serve(async req=>{
 if(req.method!=="POST")return reply(405,"Method not allowed");
 if(!(key.startsWith("sk_live_")||key.startsWith("rk_live_"))||!whsec.startsWith("whsec_")||!url||!service)return reply(503,"Live payment credentials not configured");
 const raw=await req.text(),sig=req.headers.get("stripe-signature");if(!sig||raw.length>200000)return reply(400,"Bad request");
 const stripe=new Stripe(key);let ev:Stripe.Event;
 try{ev=await stripe.webhooks.constructEventAsync(raw,sig,whsec,undefined,Stripe.createSubtleCryptoProvider())}catch{return reply(400,"Invalid signature")}
 if(ev.livemode!==true)return reply(403,"Test events refused");
 const admin=createClient(url,service,{auth:{persistSession:false,autoRefreshToken:false}});
 const relevant=new Set(["checkout.session.completed","checkout.session.async_payment_succeeded","checkout.session.async_payment_failed","invoice.paid","invoice.payment_failed","customer.subscription.updated","customer.subscription.deleted"]);
 if(!relevant.has(ev.type))return reply(200,"Ignored");
 const object=ev.data.object as any;
 const recorded=await admin.rpc("record_stripe_live_event",{p_id:ev.id,p_type:ev.type,p_object:object.id||"",p_occurred:new Date(ev.created*1000).toISOString()});
 if(recorded.error)return reply(503,"Event log error");
 try{
  let partnerInvoice:Stripe.Invoice|null=null;
  let partnerSession:Stripe.Checkout.Session|null=null;
  if(ev.type==="invoice.paid"&&object.amount_paid===8000&&object.currency==="eur"&&object.billing_reason==="subscription_cycle"){
   const subscriptionId=ident(object.subscription)||ident(object.parent?.subscription_details?.subscription);
   if(subscriptionId){
    const sub=await stripe.subscriptions.retrieve(subscriptionId);
    if(sub.metadata?.akprime_partner==="p1_deferred"&&
      sub.trial_end&&object.lines?.data?.some((line:{period?:{start?:number}})=>line.period?.start===sub.trial_end)){
     const orderId=sub.metadata.akprime_live_order_id;
     const found=await admin.from("stripe_live_checkout_orders").select("stripe_session_id,status,invite_email_queued_at")
      .eq("id",orderId).eq("stripe_customer_id",ident(object.customer)).maybeSingle();
     if(found.error||!found.data?.stripe_session_id)throw Error("Partner order missing");
     if(found.data.status!=="provisioned"||!found.data.invite_email_queued_at){
      partnerSession=await stripe.checkout.sessions.retrieve(found.data.stripe_session_id);
      if(partnerSession.status!=="complete"||partnerSession.livemode!==true||ident(partnerSession.subscription)!==subscriptionId)throw Error("Partner subscription mismatch");
      partnerInvoice=object as Stripe.Invoice;
     }
    }
   }
  }
  if(partnerSession||ev.type==="checkout.session.completed"||ev.type==="checkout.session.async_payment_succeeded"){
   const session=partnerSession||(object as Stripe.Checkout.Session);
   const deferred=session.metadata?.akprime_partner==="p1_deferred";
   const partnerMarker=session.metadata?.akprime_partner;
   const mentalPartner=partnerMarker==="mental_sportif_initial_paid";
   const firstMonthPaid=partnerMarker==="p1_initial_paid"||mentalPartner;
   if(deferred&&!partnerInvoice)return reply(200,"Partner subscription: awaiting first paid invoice");
   if(!deferred&&session.payment_status!=="paid")return reply(200,"Waiting for payment");
   if(partnerInvoice&&!deferred)throw Error("Missing deferred checkout marker");
   const orderId=session.metadata?.akprime_live_order_id||"";
   if(!/^[0-9a-f-]{36}$/i.test(orderId)||session.client_reference_id!==orderId||!session.id.startsWith("cs_live_"))throw Error("Invalid order reference");
   const found=await admin.from("stripe_live_checkout_orders").select("*").eq("id",orderId).eq("stripe_session_id",session.id).maybeSingle();
   const order=found.data;
   if(found.error||!order)throw Error("Paid order not found");
   if(order.status==="provisioned"){
     if(order.invite_email_queued_at)return reply(200,"Already provisioned");
     if(!order.auth_user_id||!order.client_id)throw Error("Incomplete provisioned account");
     const link=await admin.auth.admin.generateLink({type:"recovery",email:order.email,options:{redirectTo:"https://akprime.fr/reinitialiser-mot-de-passe.html"}});
     if(link.error||!link.data?.properties?.action_link)throw Error("Unable to regenerate invitation");
     const mail=await admin.rpc("send_stripe_live_client_invite",{p_order_id:orderId,p_link:link.data.properties.action_link});
     if(mail.error||mail.data!==true)throw Error("Invitation delivery retry failed");
     return reply(200,"Invitation queued");
   }
   const expected=order.payment_mode==="monthly"?order.monthly_cents:order.total_cents;
   const paidAmount=partnerInvoice?partnerInvoice.amount_paid:session.amount_total;
   const paidCurrency=partnerInvoice?partnerInvoice.currency:session.currency;
   if(paidAmount!==expected||paidCurrency!=="eur"||session.mode!==(order.payment_mode==="monthly"?"subscription":"payment"))throw Error("Amount or currency mismatch");
   if((partnerInvoice||firstMonthPaid)&&(order.offer_code!==(mentalPartner?"mental_sportif":"performance_p1")||order.payment_mode!=="monthly"||
     expected!==(mentalPartner?10000:8000)||(mentalPartner&&order.partner_monthly_visios!==2)||order.total_cents!==expected*order.commitment_months||!order.requested_start_date||
     (partnerInvoice&&ident(partnerInvoice.customer)!==order.stripe_customer_id)))throw Error("Partner invoice mismatch");
   if(ident(session.customer)!==order.stripe_customer_id)throw Error("Customer mismatch");
   let subscriptionId:string|null=null,cancelAt:number|null=null;
   if(order.payment_mode==="monthly"){
     subscriptionId=ident(session.subscription);
     if(!subscriptionId)throw Error("Missing subscription");
     const sub=await stripe.subscriptions.retrieve(subscriptionId);
     if(sub.livemode!==true||!["active","trialing"].includes(sub.status))throw Error("Subscription not active");
     const anchor=new Date((partnerInvoice||firstMonthPaid?sub.trial_end||0:sub.billing_cycle_anchor)*1000),target=new Date(anchor);
     if(firstMonthPaid&&(!sub.trial_end||sub.metadata?.akprime_partner!==partnerMarker||
       sub.items.data.length!==1||sub.items.data[0]?.price.unit_amount!==expected||
       sub.items.data[0]?.price.currency!=="eur"||sub.items.data[0]?.price.recurring?.interval!=="month"))
      throw Error("Partner subscription terms mismatch");
     if(partnerInvoice&&(!sub.trial_end||sub.trial_end>ev.created||
       new Intl.DateTimeFormat("sv-SE",{timeZone:"Europe/Paris"}).format(anchor)!==order.requested_start_date||
       sub.items.data.length!==1||sub.items.data[0]?.price.unit_amount!==expected||
       sub.items.data[0]?.price.currency!=="eur"||sub.items.data[0]?.price.recurring?.interval!=="month"))
      throw Error("Partner subscription terms mismatch");
     const d=anchor.getUTCDate();target.setUTCDate(1);target.setUTCMonth(target.getUTCMonth()+Number(order.commitment_months)-(firstMonthPaid?1:0));
     const last=new Date(Date.UTC(target.getUTCFullYear(),target.getUTCMonth()+1,0)).getUTCDate();target.setUTCDate(Math.min(d,last));
     cancelAt=Math.floor(target.getTime()/1000);
     await stripe.subscriptions.update(subscriptionId,{cancel_at:cancelAt,proration_behavior:"none"},{idempotencyKey:"akp-live-term-"+orderId});
   }
   const saved=await admin.from("stripe_live_checkout_orders").update({status:"paid",paid_at:order.paid_at||new Date().toISOString(),stripe_subscription_id:subscriptionId,stripe_amount_paid_cents:expected,updated_at:new Date().toISOString()}).eq("id",orderId);
   if(saved.error)throw Error("Cannot mark paid");
   const existing=await admin.from("clients").select("id,auth_user_id").ilike("email",order.email).limit(2);
   if(existing.error)throw Error("Cannot check duplicate");
   if((existing.data||[]).length){await admin.from("stripe_live_checkout_orders").update({provisioning_error:"Adresse déjà associée à un dossier : intervention coach nécessaire"}).eq("id",orderId);return reply(200,"Paid: existing customer requires review")}
   const invite=await admin.auth.admin.generateLink({type:"invite",email:order.email,options:{redirectTo:"https://akprime.fr/reinitialiser-mot-de-passe.html",data:{full_name:order.full_name}}});
   if(invite.error||!invite.data?.user?.id||!invite.data?.properties?.action_link)throw Error("Cannot generate client invitation");
   const {data:clientId,error:provisionError}=await admin.rpc("provision_stripe_live_client",{
     p_order_id:orderId,p_auth_user_id:invite.data.user.id
   });
   if(provisionError||!clientId)throw Error("Atomic provisioning failed");
   const mail=await admin.rpc("send_stripe_live_client_invite",{p_order_id:orderId,p_link:invite.data.properties.action_link});
   if(mail.error||mail.data!==true)throw Error("Paid account created but invitation failed");
   if(partnerInvoice){
    const billing=await admin.rpc("record_stripe_live_billing",{p_id:ev.id,p_type:ev.type,p_sub:subscriptionId,
     p_invoice:partnerInvoice.id,p_event_time:new Date(ev.created*1000).toISOString()});
    if(billing.error)throw Error("Partner invoice reconciliation failed");
   }
   return reply(200,"Paid account provisioned and invitation queued");
  }
  if(ev.type==="checkout.session.async_payment_failed"){
   const orderId=object.metadata?.akprime_live_order_id||"";
   if(orderId)await admin.from("stripe_live_checkout_orders").update({status:"failed",updated_at:new Date().toISOString()}).eq("id",orderId).neq("status","provisioned");
  }
  if(["invoice.paid","invoice.payment_failed","customer.subscription.updated","customer.subscription.deleted"].includes(ev.type)){
    const obj=ev.data.object as any;
    let sub=ev.type.startsWith("customer.subscription.")?obj.id:ident(obj.subscription)||ident(obj.parent?.subscription_details?.subscription);
    if(!sub && ev.type.startsWith("invoice.")){
      const parent=obj.parent?.subscription_details?.subscription;
      sub=ident(parent);
    }
    if(sub){
      const {error:e}=await admin.rpc("record_stripe_live_billing",{
        p_id:ev.id,p_type:ev.type,p_sub:sub,
        p_invoice:ev.type.startsWith("invoice.")?obj.id:null,
        p_event_time:new Date(ev.created*1000).toISOString()
      });
      if(e)throw Error("Recurring billing state persistence failed");
    }
  }
  return reply(200,"Received");
 }catch(error){console.error("Stripe LIVE event processing failed:",String(error).slice(0,200));return reply(503,"Processing failed; retry")}
});