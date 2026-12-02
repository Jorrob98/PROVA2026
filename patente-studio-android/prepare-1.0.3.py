"""Apply tablet-only improvements on top of the verified 1.0.2 source."""
from pathlib import Path
import sys
root=Path(sys.argv[1])
java=root/'app/src/main/java/it/jorrob/patentetab'
def edit(path,pairs):
    s=path.read_text(encoding='utf-8')
    for a,b in pairs:
        assert s.count(a)==1, f'{path.name}: missing/ambiguous {a[:90]}'
        s=s.replace(a,b,1)
    path.write_text(s,encoding='utf-8')
edit(root/'app/build.gradle',[("versionCode 3; versionName '1.0.2'","versionCode 4; versionName '1.0.3'")])
edit(java/'TabletUpdates.java',[('return "1.0.2";','return "1.0.3";')])
p=java/'MainActivity.java'
edit(p,[
('private static final int GREEN=0xff0a4347, BACK=0xfff3f8f5;', 'private static final int GREEN=0xff153c70, BACK=0xffedf2f8;\n private final java.util.concurrent.ExecutorService probes=java.util.concurrent.Executors.newFixedThreadPool(3);\n private final Handler monitor=new Handler(Looper.getMainLooper()); private boolean foreground=false; private int refreshId=0;'),
('private void persist(){prefs.edit().putString("pcs",saved.toString()).apply();}', '''private void persist(){try{String cipher=PcVault.encrypt(saved.toString());prefs.edit().putString("pcs-secure",cipher).remove("pcs").apply();}catch(Exception e){Toast.makeText(this,"Impossibile salvare le postazioni in modo sicuro.",Toast.LENGTH_LONG).show();}}
 private void loadSaved(){try{String encrypted=prefs.getString("pcs-secure",null);if(encrypted!=null)saved=new JSONObject(PcVault.decrypt(encrypted));else{saved=new JSONObject(prefs.getString("pcs","{}"));if(saved.length()>0)persist();}}catch(Exception e){saved=new JSONObject();Toast.makeText(this,"Archivio postazioni non accessibile: ripeti il QR.",Toast.LENGTH_LONG).show();}}
 private String pcName(Pc pc){JSONObject o=saved.optJSONObject(pc.host);return o==null?"PC "+pc.host:o.optString("name","PC "+pc.host);}
 private void rename(Pc pc){EditText field=new EditText(this);field.setSingleLine(true);field.setFilters(new android.text.InputFilter[]{new android.text.InputFilter.LengthFilter(40)});field.setText(pcName(pc));new AlertDialog.Builder(this).setTitle("Nome postazione").setView(field).setNegativeButton("Annulla",null).setPositiveButton("Salva",(d,w)->{String n=field.getText().toString().trim();try{JSONObject o=saved.optJSONObject(pc.host);if(o!=null){o.put("name",n.isEmpty()?"PC "+pc.host:n);persist();showHome();}}catch(Exception ignored){}}).show();}
 private final java.util.Map<Pc,TextView> indicators=new java.util.LinkedHashMap<>();
 private final Runnable refreshTask=new Runnable(){public void run(){if(!foreground||active!=null||isFinishing())return;int id=++refreshId;for(java.util.Map.Entry<Pc,TextView> entry:indicators.entrySet()){Pc pc=entry.getKey();TextView view=entry.getValue();probes.execute(()->{boolean ok=false;try{preflight(pc);ok=true;}catch(Exception ignored){}final boolean reachable=ok;runOnUiThread(()->{if(id!=refreshId||!foreground||active!=null||isFinishing())return;view.setText(reachable?"Disponibile":"Non raggiungibile / QR da verificare");view.setTextColor(reachable?0xff12794c:0xff9a4e19);});});}monitor.postDelayed(this,30000);}};
 private void stopMonitor(){monitor.removeCallbacks(refreshTask);refreshId++;}
 private void startMonitor(){stopMonitor();if(foreground&&active==null&&!isFinishing())monitor.post(refreshTask);}
 private void diagnostics(){android.net.ConnectivityManager cm=(android.net.ConnectivityManager)getSystemService(CONNECTIVITY_SERVICE);android.net.Network net=cm==null?null:cm.getActiveNetwork();android.net.NetworkCapabilities caps=net==null?null:cm.getNetworkCapabilities(net);String wifi=caps!=null&&caps.hasTransport(android.net.NetworkCapabilities.TRANSPORT_WIFI)?"Connesso":"Non rilevato";new AlertDialog.Builder(this).setTitle("Diagnostica").setMessage("Versione: "+updates.version()+"\\nWi-Fi: "+wifi+"\\nPostazioni: "+saved.length()+"\\nFotocamera: "+(getPackageManager().hasSystemFeature(PackageManager.FEATURE_CAMERA_ANY)?"Presente":"Non rilevata")+"\\nSpazio cache disponibile: "+(getCacheDir().getUsableSpace()/1048576)+" MB\\nI controlli non registrano dati dei clienti.").setPositiveButton("OK",null).show();}
'''),
('try{saved=new JSONObject(prefs.getString("pcs","{}"));}catch(Exception ignored){} cleanCaptureCache();','loadSaved(); cleanCaptureCache();'),
('private void showHome(){generation++;','private void showHome(){stopMonitor();indicators.clear();generation++;'),
('row.addView(button("PC "+host,()->connect(pc)),new LinearLayout.LayoutParams(0,-2,1));','LinearLayout details=new LinearLayout(this);details.setOrientation(LinearLayout.VERTICAL);details.addView(button(pcName(pc),()->connect(pc)));TextView availability=label("Verifica connessione…",12);details.addView(availability);indicators.put(pc,availability);row.addView(details,new LinearLayout.LayoutParams(0,-2,1));row.addView(button("Rinomina",()->rename(pc)));'),
('panel.addView(button("Controlla aggiornamenti",()->updates.check()));','panel.addView(button("Diagnostica",this::diagnostics));panel.addView(button("Controlla aggiornamenti",()->updates.check()));'),
('14));}\n private static boolean lanHost','14));startMonitor();}\n private static boolean lanHost'),
('private void connect(Pc pc){int seq=++generation;','private void connect(Pc pc){stopMonitor();int seq=++generation;'),
('saved.put(pc.host,pc.json());persist();','String name=pcName(pc);saved.put(pc.host,pc.json().put("name",name));persist();'),
('@Override protected void onResume(){super.onResume();if(updates!=null)updates.resume();}', '@Override protected void onResume(){super.onResume();foreground=true;if(updates!=null)updates.resume();startMonitor();}\n @Override protected void onPause(){foreground=false;stopMonitor();super.onPause();}'),
('@Override protected void onDestroy(){generation++;','@Override protected void onDestroy(){foreground=false;stopMonitor();probes.shutdownNow();generation++;')
])
edit(root/'app/src/main/AndroidManifest.xml',[('<uses-permission android:name="android.permission.INTERNET" />','<uses-permission android:name="android.permission.INTERNET" />\n <uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" />')])
(java/'PcVault.java').write_text('''package it.jorrob.patentetab;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;
import java.security.KeyStore;
import java.nio.charset.StandardCharsets;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
final class PcVault {
 private static final String ALIAS="patente-studio-pc-v1";
 private static synchronized SecretKey key() throws Exception {
  KeyStore ks=KeyStore.getInstance("AndroidKeyStore");ks.load(null);
  if(!ks.containsAlias(ALIAS)){
   KeyGenerator kg=KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES,"AndroidKeyStore");
   kg.init(new KeyGenParameterSpec.Builder(ALIAS,KeyProperties.PURPOSE_ENCRYPT|KeyProperties.PURPOSE_DECRYPT).setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).setKeySize(256).build());kg.generateKey();
  }
  return (SecretKey)ks.getKey(ALIAS,null);
 }
 static String encrypt(String value)throws Exception{
  Cipher c=Cipher.getInstance("AES/GCM/NoPadding");c.init(Cipher.ENCRYPT_MODE,key());
  return Base64.encodeToString(c.getIV(),Base64.NO_WRAP)+"."+Base64.encodeToString(c.doFinal(value.getBytes(StandardCharsets.UTF_8)),Base64.NO_WRAP);
 }
 static String decrypt(String value)throws Exception{
  String[] p=value.split("\\\\.",-1);if(p.length!=2)throw new IllegalArgumentException("Invalid vault");
  Cipher c=Cipher.getInstance("AES/GCM/NoPadding");c.init(Cipher.DECRYPT_MODE,key(),new GCMParameterSpec(128,Base64.decode(p[0],Base64.NO_WRAP)));
  return new String(c.doFinal(Base64.decode(p[1],Base64.NO_WRAP)),StandardCharsets.UTF_8);
 }
}
''',encoding='utf-8')
print("Patente Studio 1.0.3 tablet source prepared")


# Additional stability and recovery hardening (on-device verification still required).
p=java/'MainActivity.java'
s=p.read_text(encoding='utf-8')
def once(a,b):
    global s
    assert s.count(a)==1, a[:80]
    s=s.replace(a,b,1)
once('prefs.edit().putString("pcs-secure",cipher).remove("pcs").apply();','String prior=prefs.getString("pcs-secure",null);SharedPreferences.Editor editor=prefs.edit();if(prior!=null)editor.putString("pcs-secure-previous",prior);if(!editor.putString("pcs-secure",cipher).remove("pcs").commit())throw new IOException("Impostazioni non salvate");')
once('saved=new JSONObject();Toast.makeText(this,"Archivio postazioni non accessibile: ripeti il QR.",Toast.LENGTH_LONG).show();','try{String previous=prefs.getString("pcs-secure-previous",null);if(previous==null)throw new IOException();saved=new JSONObject(PcVault.decrypt(previous));if(!prefs.edit().putString("pcs-secure",previous).commit())throw new IOException();Toast.makeText(this,"Postazioni recuperate dalla copia precedente.",Toast.LENGTH_LONG).show();}catch(Exception ignored){saved=new JSONObject();Toast.makeText(this,"Archivio postazioni non accessibile: ripeti il QR.",Toast.LENGTH_LONG).show();}')
once('boolean ok=false;try{preflight(pc);ok=true;}catch(Exception ignored){}final boolean reachable=ok;runOnUiThread(()->{if(id!=refreshId','long begin=SystemClock.elapsedRealtime();boolean ok=false;try{preflight(pc);ok=true;}catch(Exception ignored){}final long elapsed=SystemClock.elapsedRealtime()-begin;final boolean reachable=ok;runOnUiThread(()->{if(id!=refreshId')
once('view.setText(reachable?"Disponibile":"Non raggiungibile / QR da verificare");','view.setText(reachable?"Disponibile • "+elapsed+" ms (verifica PC)":"Non raggiungibile / QR da verificare");')
once('new AlertDialog.Builder(this).setTitle("Diagnostica").setMessage("Versione: "+updates.version()', 'String report="Versione: "+updates.version()')
once('+" MB\\nI controlli non registrano dati dei clienti.").setPositiveButton("OK",null).show();}', '+" MB\\nI controlli non registrano dati dei clienti.";new AlertDialog.Builder(this).setTitle("Diagnostica").setMessage(report).setNeutralButton("Esporta",(d,w)->{Intent share=new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT,report);startActivity(Intent.createChooser(share,"Esporta diagnostica"));}).setPositiveButton("OK",null).show();}')
once('private void captureNative(){try{File dir=', 'private void captureNative(){try{if(getCacheDir().getUsableSpace()<32L*1024*1024){cancelChooser();new AlertDialog.Builder(this).setMessage("Spazio libero insufficiente per acquisire la fotografia. Libera memoria sul tablet.").setPositiveButton("OK",null).show();return;}File dir=')
once('panel.addView(button("Controlla aggiornamenti",()->updates.check()));','panel.addView(button("Controlla aggiornamenti",()->updates.check(false,()->active==null&&!isFinishing())));')
once('if(!APP_ID.equals(h.optString("app_id")))throw new IOException("Non è un PC Patente Studio");','if(!APP_ID.equals(h.optString("app_id")))throw new IOException("Non è un PC Patente Studio");String ver=h.optString("version","");if(ver.matches("[0-9]{1,5}\\\\.[0-9]{1,5}\\\\.[0-9]{1,5}")){String[] v=ver.split("\\\\.");if(Integer.parseInt(v[0])==0&&(Integer.parseInt(v[1])<8||(Integer.parseInt(v[1])==8&&Integer.parseInt(v[2])<8)))throw new IOException("Aggiorna Patente Studio PC alla 0.8.8 o successiva");}')
once('web.loadUrl(pc.origin()+"/#pair="+pc.token);','WebView opened=web;int current=generation;new Handler(Looper.getMainLooper()).postDelayed(()->{if(generation==current&&web==opened&&active==pc&&!isFinishing()&&opened.getProgress()<100){Toast.makeText(this,"Caricamento lento. Verifica Wi-Fi e PC; la schermata non viene ricaricata automaticamente.",Toast.LENGTH_LONG).show();}},18000);web.loadUrl(pc.origin()+"/#pair="+pc.token);')
p.write_text(s,encoding='utf-8')
edit(java/'TabletUpdates.java',[
('if(busy||closed)return;busy=true;cancelled=false;', 'if(busy||closed)return;if(a.getCacheDir().getUsableSpace()<size+32L*1024*1024){message("Aggiornamento","Spazio libero insufficiente. Libera memoria e riprova.");return;}busy=true;cancelled=false;'),
('.setPositiveButton("Installa",(d,w)->download(v,name,sha,size,code))','.setPositiveButton("Installa",(d,w)->{if(available.getAsBoolean())download(v,name,sha,size,code);})')
])
p=root/'app/src/main/res/values/styles.xml'
s=p.read_text(encoding='utf-8').replace('#0A6268','#23538E').replace('#0A4347','#153C70')
p.write_text(s,encoding='utf-8')
print("Additional tablet stability changes prepared")


# Origin-scoped encrypted draft storage; used only by the coordinated PC web client.
edit(root/'app/build.gradle',[("implementation 'androidx.core:core:1.13.1'","implementation 'androidx.core:core:1.13.1'\n implementation 'androidx.webkit:webkit:1.12.1'")])
(java/'DraftVault.java').write_text('''package it.jorrob.patentetab;

import android.content.Context;
import android.util.AtomicFile;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Locale;
import org.json.JSONObject;

final class DraftVault {
 private static final int MAX=12*1024*1024;
 private final AtomicFile file;
 private final String scope;
 DraftVault(Context context,String token)throws Exception {
  byte[] hash=MessageDigest.getInstance("SHA-256").digest(("patente-draft-v1:"+token).getBytes(StandardCharsets.UTF_8));
  StringBuilder id=new StringBuilder();for(byte b:hash)id.append(String.format(Locale.ROOT,"%02x",b&255));
  scope=id.toString();
  File dir=new File(context.getNoBackupFilesDir(),"drafts");
  if(!dir.isDirectory()&&!dir.mkdirs())throw new IOException("Draft storage unavailable");
  file=new AtomicFile(new File(dir,scope+".enc"));
 }
 synchronized JSONObject read()throws Exception{
  byte[] bytes;
  try(InputStream in=file.openRead();ByteArrayOutputStream out=new ByteArrayOutputStream()){
   byte[] buf=new byte[32768];int n;while((n=in.read(buf))!=-1){if(out.size()+n>MAX*2L)throw new IOException("Draft too large");out.write(buf,0,n);}bytes=out.toByteArray();
  }catch(FileNotFoundException e){if(file.getBaseFile().exists()||new File(file.getBaseFile().getPath()+".bak").exists())throw e;return new JSONObject().put("schema",1).put("pending",new org.json.JSONArray()).put("draft",JSONObject.NULL);}
  JSONObject envelope=new JSONObject(PcVault.decrypt(new String(bytes,StandardCharsets.UTF_8)));
  if(!scope.equals(envelope.getString("scope")))throw new SecurityException("Draft scope mismatch");
  return envelope.getJSONObject("state");
 }
 synchronized void write(JSONObject state)throws Exception{
  if(state.getInt("schema")!=1||state.getJSONArray("pending").length()>9||!state.has("draft"))throw new IOException("Invalid draft");
  byte[] plain=new JSONObject().put("scope",scope).put("state",state).toString().getBytes(StandardCharsets.UTF_8);
  if(plain.length>MAX)throw new IOException("Draft too large");
  byte[] data=PcVault.encrypt(new String(plain,StandardCharsets.UTF_8)).getBytes(StandardCharsets.UTF_8);
  FileOutputStream out=null;try{out=file.startWrite();out.write(data);out.getFD().sync();file.finishWrite(out);}catch(Exception e){if(out!=null)file.failWrite(out);throw e;}
 }
}
''',encoding='utf-8')
p=java/'MainActivity.java'
edit(p,[
('private final java.util.concurrent.ExecutorService probes=java.util.concurrent.Executors.newFixedThreadPool(3);','private final java.util.concurrent.ExecutorService probes=java.util.concurrent.Executors.newFixedThreadPool(3);\n private final java.util.concurrent.ExecutorService draftIO=java.util.concurrent.Executors.newSingleThreadExecutor();'),
('private void openWeb(Pc pc){body.removeAllViews();web=new WebView(this);','''private void bindDraftVault(WebView view,Pc pc){
  if(!androidx.webkit.WebViewFeature.isFeatureSupported(androidx.webkit.WebViewFeature.WEB_MESSAGE_LISTENER))return;
  try{
   DraftVault vault=new DraftVault(this,pc.token);
   androidx.webkit.WebViewCompat.addWebMessageListener(view,"PatenteDraft",Collections.singleton(pc.origin()),(sender,message,origin,mainFrame,reply)->{
    if(!mainFrame||sender!=web||active!=pc||!verified||!sameOrigin(origin.toString(),pc)||isFinishing())return;
    String raw=message.getData();if(raw==null||raw.length()>12*1024*1024)return;
    try{JSONObject req=new JSONObject(raw);String id=req.getString("id"),op=req.getString("op");if(!id.matches("[A-Za-z0-9-]{1,80}")||(!"get".equals(op)&&!"put".equals(op)))return;
     draftIO.execute(()->{JSONObject response=new JSONObject();try{response.put("id",id);if("get".equals(op))response.put("state",vault.read());else vault.write(req.getJSONObject("state"));response.put("ok",true);}catch(Exception e){try{response.put("id",id).put("ok",false).put("error","Archivio locale non disponibile");}catch(Exception ignored){}}
      runOnUiThread(()->{if(sender==web&&active==pc&&verified&&!isFinishing())try{reply.postMessage(response.toString());}catch(Exception ignored){}});
     });
    }catch(Exception ignored){}
   });
  }catch(Exception e){Toast.makeText(this,"Recupero locale non disponibile. Verifica Android System WebView.",Toast.LENGTH_LONG).show();}
 }
 private void toggleDedicated(){try{ActivityManager manager=(ActivityManager)getSystemService(ACTIVITY_SERVICE);if(manager!=null&&manager.getLockTaskModeState()!=ActivityManager.LOCK_TASK_MODE_NONE){stopLockTask();return;}new AlertDialog.Builder(this).setTitle("Tablet dedicato").setMessage("Android può fissare Patente Studio sullo schermo. Segui le istruzioni del dispositivo per attivarlo e uscire.").setNegativeButton("Annulla",null).setPositiveButton("Attiva",(d,w)->{try{startLockTask();}catch(Exception e){Toast.makeText(this,"Blocco schermo non disponibile",Toast.LENGTH_LONG).show();}}).show();}catch(Exception e){Toast.makeText(this,"Blocco schermo non disponibile",Toast.LENGTH_LONG).show();}}
 private void openWeb(Pc pc){body.removeAllViews();web=new WebView(this);bindDraftVault(web,pc);'''),
('panel.addView(button("Diagnostica",this::diagnostics));','panel.addView(button("Diagnostica",this::diagnostics));panel.addView(button("Modalità tablet dedicato",this::toggleDedicated));'),
('probes.shutdownNow();generation++;','probes.shutdownNow();draftIO.shutdown();generation++;')
])
print("Origin-restricted draft vault and Android screen pinning prepared")


# Reconnect only on temporary transport errors, never bypass a new certificate.
p=java/'MainActivity.java'
edit(p,[
('private void connect(Pc pc){stopMonitor();int seq=++generation;', '''private void connect(Pc pc){connect(pc,0);}
 private static boolean temporaryNetworkFailure(Throwable e){for(Throwable t=e;t!=null;t=t.getCause()){if(t instanceof javax.net.ssl.SSLException||t instanceof java.security.cert.CertificateException)return false;if(t instanceof java.net.ConnectException||t instanceof java.net.SocketTimeoutException||t instanceof java.net.NoRouteToHostException)return true;}return false;}
 private void saveVerifiedPc(Pc pc)throws JSONException{
  String name=pcName(pc);List<String> obsolete=new ArrayList<>();Iterator<String> it=saved.keys();
  while(it.hasNext()){String host=it.next();JSONObject obj=saved.optJSONObject(host);if(!host.equals(pc.host)&&obj!=null&&pc.token.equals(obj.optString("token"))){name=obj.optString("name",name);obsolete.add(host);}}
  for(String host:obsolete)saved.remove(host);
  saved.put(pc.host,pc.json().put("name",name));persist();
 }
 private void connect(Pc pc,int attempt){stopMonitor();int seq=++generation;'''),
('String name=pcName(pc);saved.put(pc.host,pc.json().put("name",name));persist();','saveVerifiedPc(pc);'),
('body.addView(button("Riprova",()->connect(pc)));body.addView(button("Torna alle postazioni",this::showHome));','''body.addView(button("Riprova",()->connect(pc)));body.addView(button("Torna alle postazioni",this::showHome));if(temporaryNetworkFailure(e)&&attempt<3&&foreground){int wait=5000*(1<<attempt);status.append("\\nNuovo tentativo automatico tra "+(wait/1000)+" secondi.");monitor.postDelayed(()->{if(foreground&&!isFinishing()&&seq==generation&&active==pc&&!verified)connect(pc,attempt+1);},wait);}'''),
('WebSettings s=web.getSettings();s.setJavaScriptEnabled(true);','WebSettings s=web.getSettings();s.setUserAgentString(s.getUserAgentString()+" PatenteStudioAndroid/1.0.3");s.setJavaScriptEnabled(true);'),
('else vault.write(req.getJSONObject("state"));response.put("ok",true);','else{JSONObject snapshot=req.getJSONObject("state");vault.write(snapshot);response.put("empty",snapshot.isNull("draft")&&snapshot.getJSONArray("pending").length()==0);}response.put("ok",true);'),
('if(sender==web&&active==pc&&verified&&!isFinishing())try{reply.postMessage(response.toString());}','if(sender==web&&active==pc&&verified&&!isFinishing())try{if(response.optBoolean("ok")&&response.optBoolean("empty")&&chooser==null&&photoFile!=null){photoFile.delete();photoFile=null;photoUri=null;}reply.postMessage(response.toString());}')
])
print("Bounded reconnect and post-receipt capture cleanup prepared")


# DHCP recovery: learn the TLS public key only after a fully verified QR connection.
# UDP replies are address hints, never authorization. TLS possession + SAN + token remain mandatory.
p=java/'MainActivity.java'
edit(p,[
('String host,pin,token;\n  Pc(String host,String pin,String token){this.host=host;this.pin=pin;this.token=token;}','String host,pin,token,keyPin;\n  Pc(String host,String pin,String token){this(host,pin,token,"");}\n  Pc(String host,String pin,String token,String keyPin){this.host=host;this.pin=pin;this.token=token;this.keyPin=keyPin==null?"":keyPin;}'),
('return new JSONObject().put("pin",pin).put("token",token);','return new JSONObject().put("pin",pin).put("token",token).put("keyPin",keyPin);'),
('new Pc(host,obj.optString("pin"),obj.optString("token"))','new Pc(host,obj.optString("pin"),obj.optString("token"),obj.optString("keyPin"))'),
('private static void validateLeaf(X509Certificate c,Pc pc)throws Exception{','private static String shaHex(byte[] raw)throws Exception{StringBuilder out=new StringBuilder();for(byte b:MessageDigest.getInstance("SHA-256").digest(raw))out.append(String.format(Locale.ROOT,"%02x",b&255));return out.toString();}\n private static boolean equalPin(String a,String b){return b!=null&&b.matches("[a-f0-9]{64}")&&MessageDigest.isEqual(a.getBytes(StandardCharsets.US_ASCII),b.getBytes(StandardCharsets.US_ASCII));}\n private static void validateLeaf(X509Certificate c,Pc pc)throws Exception{'),
('if(!MessageDigest.isEqual(s.toString().getBytes(StandardCharsets.US_ASCII),pc.pin.getBytes(StandardCharsets.US_ASCII)))throw new CertificateException("Certificato diverso dal QR");','if(!equalPin(s.toString(),pc.pin)&&!equalPin(shaHex(c.getPublicKey().getEncoded()),pc.keyPin))throw new CertificateException("Identità TLS della postazione diversa dal QR");'),
('SSLSocketFactory factory,boolean auth)throws Exception','SSLSocketFactory factory,boolean auth,int timeout)throws Exception'),
('c.setConnectTimeout(6000);c.setReadTimeout(6000);','c.setConnectTimeout(timeout);c.setReadTimeout(timeout);'),
('private static void preflight(Pc pc)throws Exception{if(!lanHost(pc.host))','private static Pc preflight(Pc pc)throws Exception{return preflight(pc,6000);}\n private static Pc preflight(Pc pc,int timeout)throws Exception{final java.util.concurrent.atomic.AtomicReference<X509Certificate> leaf=new java.util.concurrent.atomic.AtomicReference<>();if(!lanHost(pc.host))'),
('validateLeaf(c[0],pc);}catch(Exception e){throw new CertificateException(e);}','validateLeaf(c[0],pc);leaf.set(c[0]);}catch(Exception e){throw new CertificateException(e);}'),
('ctx.getSocketFactory(),false);','ctx.getSocketFactory(),false,timeout);'),
('ctx.getSocketFactory(),true);','ctx.getSocketFactory(),true,timeout);'),
('if(!"capture".equals(role.optString("role")))throw new IOException("QR non autorizzato per tablet");}','if(!"capture".equals(role.optString("role")))throw new IOException("QR non autorizzato per tablet");X509Certificate cert=leaf.get();if(cert==null)throw new CertificateException("Identità della postazione non disponibile");String kp=h.optBoolean("ip_recovery",false)?shaHex(cert.getPublicKey().getEncoded()):"";return new Pc(pc.host,shaHex(cert.getEncoded()),pc.token,kp);}'),
('private void connect(Pc pc){connect(pc,0);}','''private Pc resolvePc(Pc known)throws Exception{
  try{return preflight(known);}catch(Exception initial){
   if(!known.keyPin.matches("[a-f0-9]{64}"))throw initial;
   for(String host:discoverAddresses()){
    if(host.equals(known.host))continue;
    try{Pc moved=preflight(new Pc(host,known.pin,known.token,known.keyPin),1800);if(equalPin(moved.keyPin,known.keyPin))return moved;}catch(Exception ignored){}
   }
   throw initial;
  }
 }
 private Set<String> discoverAddresses(){
  Set<String> found=new LinkedHashSet<>();
  android.net.ConnectivityManager cm=(android.net.ConnectivityManager)getSystemService(CONNECTIVITY_SERVICE);
  android.net.Network network=cm==null?null:cm.getActiveNetwork();
  android.net.NetworkCapabilities cap=network==null?null:cm.getNetworkCapabilities(network);
  if(cap==null||cap.hasTransport(android.net.NetworkCapabilities.TRANSPORT_VPN)||(!cap.hasTransport(android.net.NetworkCapabilities.TRANSPORT_WIFI)&&!cap.hasTransport(android.net.NetworkCapabilities.TRANSPORT_ETHERNET)))return found;
  android.net.LinkProperties links=cm.getLinkProperties(network);if(links==null)return found;
  try(DatagramSocket socket=new DatagramSocket()){
   network.bindSocket(socket);socket.setBroadcast(true);
   byte[] nonce=new byte[16];new java.security.SecureRandom().nextBytes(nonce);StringBuilder id=new StringBuilder();for(byte b:nonce)id.append(String.format(Locale.ROOT,"%02x",b&255));
   byte[] query=("PSDISCOVER1 "+id).getBytes(StandardCharsets.US_ASCII);
   Set<InetAddress> destinations=new LinkedHashSet<>();
   for(android.net.LinkAddress link:links.getLinkAddresses()){
    InetAddress ip=link.getAddress();int prefix=link.getPrefixLength();if(!(ip instanceof Inet4Address)||!lanHost(ip.getHostAddress())||prefix<8||prefix>30)continue;
    byte[] b=ip.getAddress();int n=((b[0]&255)<<24)|((b[1]&255)<<16)|((b[2]&255)<<8)|(b[3]&255);int broadcast=n|(-1>>>prefix);
    destinations.add(InetAddress.getByAddress(new byte[]{(byte)(broadcast>>>24),(byte)(broadcast>>>16),(byte)(broadcast>>>8),(byte)broadcast}));
   }
   if(destinations.isEmpty())return found;
   for(InetAddress dest:destinations)socket.send(new DatagramPacket(query,query.length,dest,18887));
   long until=SystemClock.elapsedRealtime()+1600;
   while(found.size()<6&&SystemClock.elapsedRealtime()<until){
    socket.setSoTimeout((int)Math.max(1,until-SystemClock.elapsedRealtime()));
    byte[] buf=new byte[128];DatagramPacket response=new DatagramPacket(buf,buf.length);
    try{socket.receive(response);}catch(SocketTimeoutException e){break;}
    String host=response.getAddress().getHostAddress();
    if(response.getPort()==18887&&lanHost(host)&&response.getLength()==query.length&&MessageDigest.isEqual(query,Arrays.copyOf(buf,response.getLength())))found.add(host);
   }
  }catch(Exception ignored){}
  return found;
 }
 private void connect(Pc pc){connect(pc,0);}'''),
('String name=pcName(pc);List<String> obsolete=new ArrayList<>();','JSONObject collision=saved.optJSONObject(pc.host);if(collision!=null&&!pc.token.equals(collision.optString("token")))return;\n  String name=pcName(pc);List<String> obsolete=new ArrayList<>();'),
('try{preflight(pc);runOnUiThread(()->{if(seq!=generation||isFinishing())return;try{saveVerifiedPc(pc);}catch(Exception ignored){}verified=true;openWeb(pc);});}','try{Pc ready=resolvePc(pc);runOnUiThread(()->{if(seq!=generation||isFinishing())return;active=ready;try{saveVerifiedPc(ready);}catch(Exception ignored){}verified=true;if(!ready.host.equals(pc.host))Toast.makeText(this,"Postazione ritrovata in sicurezza al nuovo indirizzo.",Toast.LENGTH_LONG).show();openWeb(ready);});}')
])
print("Bounded LAN discovery with previously authenticated TLS public key prepared")


# Presentation only. Keep all original action callbacks and networking intact.
p=java/'MainActivity.java'
edit(p,[
('private static final int GREEN=0xff153c70, BACK=0xffedf2f8;', 'private static final int GREEN=0xff16375d, BACK=0xffeef3f8; private static final int BLUE=0xff245da8, BORDER=0xffd5e0ed, MUTED=0xff516880;'),
('bar.setPadding(dp(16),dp(8),dp(12),dp(8));','bar.setPadding(dp(20),dp(10),dp(16),dp(10));'),
('title.setTextSize(21);','title.setTextSize(22);title.setGravity(Gravity.CENTER_VERTICAL);'),
('bar.addView(title,new LinearLayout.LayoutParams(0,dp(44),1));','bar.addView(title,new LinearLayout.LayoutParams(0,dp(48),1));'),
('change.setText("Cambia PC");','change.setText("Cambia PC");styleButton(change,false);'),
('private Button button(String text,Runnable run){Button b=new Button(this);b.setText(text);b.setAllCaps(false);b.setOnClickListener(v->run.run());return b;}','''private android.graphics.drawable.GradientDrawable surface(int fill,int line,int radius){android.graphics.drawable.GradientDrawable d=new android.graphics.drawable.GradientDrawable();d.setColor(fill);d.setCornerRadius(dp(radius));if(line!=0)d.setStroke(dp(1),line);return d;}
 private void styleButton(Button b,boolean primary){b.setAllCaps(false);b.setTextSize(15);b.setTypeface(android.graphics.Typeface.create("sans-serif-medium",android.graphics.Typeface.NORMAL));b.setTextColor(primary?Color.WHITE:GREEN);b.setMinHeight(dp(48));b.setMinimumHeight(dp(48));b.setMinWidth(0);b.setMinimumWidth(0);b.setPadding(dp(12),dp(10),dp(12),dp(10));b.setBackground(new android.graphics.drawable.RippleDrawable(android.content.res.ColorStateList.valueOf(0x33245da8),surface(primary?BLUE:0xfff4f7fb,primary?0:BORDER,12),null));}
 private Button button(String text,Runnable run){Button b=new Button(this);b.setText(text);styleButton(b,true);b.setOnClickListener(v->run.run());return b;}
 private Button secondary(String text,Runnable run){Button b=button(text,run);styleButton(b,false);return b;}
 private void spaced(LinearLayout parent,View child,int margin){LinearLayout.LayoutParams params=new LinearLayout.LayoutParams(-1,-2);params.bottomMargin=dp(margin);parent.addView(child,params);}
 private LinearLayout homePanel(){return new LinearLayout(this){@Override protected void onMeasure(int w,int h){int max=dp(800);int width=View.MeasureSpec.getSize(w);super.onMeasure(View.MeasureSpec.makeMeasureSpec(Math.min(width,max),View.MeasureSpec.EXACTLY),h);}};}
'''),
('LinearLayout panel=new LinearLayout(this);panel.setOrientation(LinearLayout.VERTICAL);panel.setPadding(dp(24),dp(24),dp(24),dp(24));scroll.addView(panel);body.addView(scroll);panel.addView(label("Scegli una postazione",24));panel.addView(label("Collega il tablet scansionando il QR mostrato in Patente Studio sul PC (versione 0.8.8 o successiva).",16));panel.addView(button("Scansiona QR del PC",','LinearLayout panel=homePanel();panel.setOrientation(LinearLayout.VERTICAL);panel.setPadding(dp(20),dp(20),dp(20),dp(20));scroll.setFillViewport(true);android.widget.FrameLayout.LayoutParams center=new android.widget.FrameLayout.LayoutParams(-1,-2,Gravity.TOP|Gravity.CENTER_HORIZONTAL);scroll.addView(panel,center);body.addView(scroll,new LinearLayout.LayoutParams(-1,-1));TextView heading=label("Postazioni",28);heading.setTypeface(null,android.graphics.Typeface.BOLD);spaced(panel,heading,6);TextView hint=label("Seleziona un PC o aggiungilo tramite QR (PC 0.8.8 o successivo).",14);hint.setTextColor(MUTED);spaced(panel,hint,14);spaced(panel,button("Scansiona QR del PC",'),
('.setOrientationLocked(false).initiateScan()));Iterator<String> it=', '.setOrientationLocked(false).initiateScan()),18);Iterator<String> it='),
('LinearLayout row=new LinearLayout(this);LinearLayout details=new LinearLayout(this);details.setOrientation(LinearLayout.VERTICAL);details.addView(button(pcName(pc),()->connect(pc)));TextView availability=label("Verifica connessione…",12);details.addView(availability);indicators.put(pc,availability);row.addView(details,new LinearLayout.LayoutParams(0,-2,1));row.addView(button("Rinomina",()->rename(pc)));row.addView(button("Rimuovi",','LinearLayout card=new LinearLayout(this);card.setOrientation(LinearLayout.VERTICAL);card.setPadding(dp(14),dp(12),dp(14),dp(12));card.setBackground(surface(Color.WHITE,BORDER,16));TextView pcTitle=label(pcName(pc),19);pcTitle.setTypeface(null,android.graphics.Typeface.BOLD);card.addView(pcTitle);TextView availability=label("● Verifica connessione…",14);availability.setTextColor(MUTED);spaced(card,availability,9);indicators.put(pc,availability);spaced(card,button("Collega",()->connect(pc)),9);LinearLayout row=new LinearLayout(this);row.setOrientation(LinearLayout.HORIZONTAL);LinearLayout.LayoutParams left=new LinearLayout.LayoutParams(0,-2,1);left.rightMargin=dp(8);row.addView(secondary("Rinomina",()->rename(pc)),left);row.addView(secondary("Rimuovi",'),
('saved.remove(host);persist();showHome();}).show()));panel.addView(row);','saved.remove(host);persist();showHome();}).show()),new LinearLayout.LayoutParams(0,-2,1));card.addView(row);spaced(panel,card,12);'),
('panel.addView(button("Diagnostica",this::diagnostics));panel.addView(button("Modalità tablet dedicato",this::toggleDedicated));panel.addView(button("Controlla aggiornamenti",()->updates.check(false,()->active==null&&!isFinishing())));panel.addView(label("Versione "+updates.version()+" • Foto e firme rimangono sulla rete locale dell\'agenzia.",14));','panel.addView(label("Strumenti",18));spaced(panel,secondary("Diagnostica",this::diagnostics),8);spaced(panel,secondary("Modalità tablet dedicato",this::toggleDedicated),8);spaced(panel,secondary("Controlla aggiornamenti",()->updates.check(false,()->active==null&&!isFinishing())),8);TextView foot=label("Versione "+updates.version()+" • Rete locale",12);foot.setTextColor(MUTED);panel.addView(foot);'),
('view.setText(reachable?"Disponibile • "+elapsed+" ms (verifica PC)":"Non raggiungibile / QR da verificare");view.setTextColor(reachable?0xff12794c:0xff9a4e19);','view.setText(reachable?"● Disponibile · "+elapsed+" ms":"● Non raggiungibile / QR da verificare");view.setTextColor(reachable?0xff12794c:0xffb42338);')
])
p=root/'app/src/main/res/drawable/app_icon.xml'
s=p.read_text(encoding='utf-8').replace('#0A4347','#16375D').replace('#0A6268','#245DA8')
p.write_text(s,encoding='utf-8')
p=root/'app/src/main/res/values/styles.xml'
s=p.read_text(encoding='utf-8').replace('#153C70','#16375D').replace('#23538E','#245DA8')
p.write_text(s,encoding='utf-8')
# New build number permits updating a previously installed 1.0.3 candidate without uninstalling.
edit(root/'app/build.gradle',[("versionCode 4; versionName '1.0.3'","versionCode 5; versionName '1.0.4'")])
edit(java/'TabletUpdates.java',[('return "1.0.3";','return "1.0.4";')])
# User agent is deliberately preserved to avoid changing compatibility behavior.
print("Visual-only Android candidate prepared")


# Tablet-only 1.0.5: compact paged home and responsive presentation of existing capture steps.
p=java/'MainActivity.java'
s=p.read_text(encoding='utf-8')
a=s.index(' private void showHome(){')
b=s.index('\n',a)
assert 'startMonitor();}' in s[a:b] and 'ScrollView scroll' in s[a:b]
s=s[:a]+''' private int homePage=0;
 private void toolsMenu(){new AlertDialog.Builder(this).setTitle("Strumenti").setItems(new String[]{"Diagnostica","Modalità tablet dedicato","Controlla aggiornamenti"},(d,i)->{if(i==0)diagnostics();else if(i==1)toggleDedicated();else updates.check(false,()->active==null&&!isFinishing());}).setNegativeButton("Chiudi",null).show();}
 private void pcMenu(Pc pc){new AlertDialog.Builder(this).setTitle(pcName(pc)).setItems(new String[]{"Rinomina","Rimuovi"},(d,i)->{if(i==0)rename(pc);else new AlertDialog.Builder(this).setMessage("Rimuovere questa postazione?").setNegativeButton("Annulla",null).setPositiveButton("Rimuovi",(x,w)->{saved.remove(pc.host);persist();showHome();}).show();}).show();}
 private void showHome(){stopMonitor();indicators.clear();generation++;verified=false;stopWeb();active=null;shell();drawHome();}
 private void drawHome(){
  stopMonitor();indicators.clear();body.removeAllViews();
  int w=getResources().getConfiguration().screenWidthDp,h=getResources().getConfiguration().screenHeightDp;
  int columns=w>=850?3:w>=480?2:1,rows=h>=780?3:h>=540?2:1;
  int capacity=Math.min(6,columns*rows);
  java.util.List<Pc> pcs=new ArrayList<>();Iterator<String> it=saved.keys();while(it.hasNext()){String host=it.next();JSONObject obj=saved.optJSONObject(host);if(obj!=null)pcs.add(new Pc(host,obj.optString("pin"),obj.optString("token"),obj.optString("keyPin")));}
  int pages=Math.max(1,(pcs.size()+capacity-1)/capacity);homePage=Math.min(Math.max(0,homePage),pages-1);
  LinearLayout panel=new LinearLayout(this);panel.setOrientation(LinearLayout.VERTICAL);panel.setPadding(dp(16),dp(10),dp(16),dp(10));body.addView(panel,new LinearLayout.LayoutParams(-1,-1));
  LinearLayout heading=new LinearLayout(this);heading.setGravity(Gravity.CENTER_VERTICAL);TextView title=label("Scegli postazione",22);title.setTypeface(null,android.graphics.Typeface.BOLD);heading.addView(title,new LinearLayout.LayoutParams(0,-2,1));TextView count=label(pcs.size()+" PC",13);count.setTextColor(MUTED);heading.addView(count);panel.addView(heading);
  spaced(panel,button("+  Scansiona QR del PC",()->new IntentIntegrator(this).setDesiredBarcodeFormats(IntentIntegrator.QR_CODE).setPrompt("Inquadra il QR di Patente Studio sul PC").setBeepEnabled(false).setOrientationLocked(false).initiateScan()),8);
  LinearLayout grid=new LinearLayout(this);grid.setOrientation(LinearLayout.VERTICAL);panel.addView(grid,new LinearLayout.LayoutParams(-1,0,1));
  if(pcs.isEmpty()){TextView empty=label("Nessuna postazione salvata. Scansiona il QR sul PC per iniziare.",16);empty.setGravity(Gravity.CENTER);empty.setTextColor(MUTED);grid.addView(empty,new LinearLayout.LayoutParams(-1,0,1));}
  else {int start=homePage*capacity,end=Math.min(start+capacity,pcs.size());int shownRows=(end-start+columns-1)/columns;
   for(int r=0;r<shownRows;r++){LinearLayout row=new LinearLayout(this);row.setOrientation(LinearLayout.HORIZONTAL);grid.addView(row,new LinearLayout.LayoutParams(-1,0,1));
    for(int c=0;c<columns;c++){int index=start+r*columns+c;LinearLayout.LayoutParams cp=new LinearLayout.LayoutParams(0,-1,1);cp.setMargins(dp(4),dp(4),dp(4),dp(4));if(index>=end){row.addView(new View(this),cp);continue;}Pc pc=pcs.get(index);
     LinearLayout card=new LinearLayout(this);card.setOrientation(LinearLayout.VERTICAL);card.setGravity(Gravity.CENTER_VERTICAL);card.setPadding(dp(10),dp(4),dp(10),dp(4));card.setBackground(surface(Color.WHITE,BORDER,14));row.addView(card,cp);
     LinearLayout top=new LinearLayout(this);top.setGravity(Gravity.CENTER_VERTICAL);TextView name=label(pcName(pc),16);name.setSingleLine(true);name.setEllipsize(android.text.TextUtils.TruncateAt.END);name.setTypeface(null,android.graphics.Typeface.BOLD);name.setContentDescription(pcName(pc));top.addView(name,new LinearLayout.LayoutParams(0,-2,1));Button menu=secondary("⋯",()->pcMenu(pc));menu.setContentDescription("Opzioni "+pcName(pc));top.addView(menu,new LinearLayout.LayoutParams(dp(48),dp(48)));card.addView(top);
     TextView available=label("● Verifica in corso",12);available.setSingleLine(true);available.setEllipsize(android.text.TextUtils.TruncateAt.END);available.setPadding(0,0,0,dp(4));available.setTextColor(MUTED);card.addView(available);indicators.put(pc,available);card.addView(button("Collega",()->connect(pc)),new LinearLayout.LayoutParams(-1,dp(48)));
    }
   }
  }
  if(pages>1){LinearLayout nav=new LinearLayout(this);nav.setGravity(Gravity.CENTER_VERTICAL);Button prev=secondary("‹ Precedenti",()->{homePage--;drawHome();});prev.setEnabled(homePage>0);nav.addView(prev,new LinearLayout.LayoutParams(0,-2,1));TextView page=label((homePage+1)+" / "+pages,13);page.setGravity(Gravity.CENTER);nav.addView(page,new LinearLayout.LayoutParams(dp(70),-2));Button next=secondary("Successive ›",()->{homePage++;drawHome();});next.setEnabled(homePage+1<pages);nav.addView(next,new LinearLayout.LayoutParams(0,-2,1));panel.addView(nav);}
  LinearLayout foot=new LinearLayout(this);foot.setGravity(Gravity.CENTER_VERTICAL);TextView version=label("v"+updates.version()+" · Rete locale",12);version.setTextColor(MUTED);foot.addView(version,new LinearLayout.LayoutParams(0,-2,1));foot.addView(secondary("Strumenti",this::toolsMenu));panel.addView(foot);startMonitor();
 }
 @Override public void onConfigurationChanged(android.content.res.Configuration config){super.onConfigurationChanged(config);if(active==null&&body!=null)drawHome();}
'''+s[b:]
# use the literal from the original Java line, without changing its existing behavior
old="""if(sameOrigin(url,pc))w.evaluateJavascript("(function(){var x=document.querySelector('label[for=photoUpload]');if(x)x.textContent='Scatta o carica foto (Android)';})()",null);"""
assert s.count(old)==1
s=s.replace(old,old+'if(verified&&active==pc&&web==w&&sameOrigin(url,pc))applyCaptureStyle(w);')
pos=s.index(' private void probeConnection(')
s=s[:pos]+''' private void applyCaptureStyle(WebView w){
  try(InputStream in=getAssets().open("tablet-capture.css");ByteArrayOutputStream out=new ByteArrayOutputStream()){
   byte[] buffer=new byte[4096];int n;while((n=in.read(buffer))!=-1)out.write(buffer,0,n);
   String css=new String(out.toByteArray(),StandardCharsets.UTF_8);
   w.evaluateJavascript("(function(){var c=document.getElementById('captureScreen');if(!c)return;document.documentElement.classList.add('ps-native-compact');var s=document.getElementById('ps-native-compact-style');if(!s){s=document.createElement('style');s.id='ps-native-compact-style';document.head.appendChild(s);}s.textContent="+JSONObject.quote(css)+";})()",null);
  }catch(IOException ignored){}
 }
'''+s[pos:]
p.write_text(s,encoding='utf-8')
assets=root/'app/src/main/assets'
assets.mkdir(parents=True,exist_ok=True)
(assets/'tablet-capture.css').write_text('''/* Scoped to the native tablet, no changes to actions, inputs or validation. */
html.ps-native-compact:has(#captureScreen:not(.hidden)){--ps-blue:#245da8;--ps-ink:#16375d;--ps-muted:#516880;--primary:#245da8;--primary-dark:#16375d;--bg:#eef3f8;--border:#d5e0ed;--ink:#16375d;min-height:100%}
html.ps-native-compact:has(#captureScreen:not(.hidden)) body{margin:0!important;background:#eef3f8!important;min-width:0!important}
html.ps-native-compact:has(#captureScreen:not(.hidden)) #appShell{min-height:100dvh!important;display:flex!important;flex-direction:column!important}
html.ps-native-compact:has(#captureScreen:not(.hidden)) #appShell>.topbar{height:44px!important;min-height:44px!important;padding:3px 12px!important;flex-wrap:nowrap!important;gap:8px!important;background:white!important;border-bottom:1px solid #d5e0ed!important}
html.ps-native-compact:has(#captureScreen:not(.hidden)) .topbar .brand{gap:7px!important}
html.ps-native-compact:has(#captureScreen:not(.hidden)) .topbar .brand-mark{width:29px!important;height:29px!important;background:#16375d!important}
html.ps-native-compact:has(#captureScreen:not(.hidden)) .topbar .brand small{display:none!important}
html.ps-native-compact:has(#captureScreen:not(.hidden)) .topbar .brand strong{font-size:15px!important;color:#16375d!important}
html.ps-native-compact:has(#captureScreen:not(.hidden)) .topbar .brand strong span{color:#245da8!important}
html.ps-native-compact:has(#captureScreen:not(.hidden)) .connection{font-size:12px!important;color:#12794c!important}
html.ps-native-compact:has(#captureScreen:not(.hidden)) .connection.offline{color:#b42338!important}
html.ps-native-compact:has(#captureScreen:not(.hidden)) #appShell>main{flex:1;min-height:0}
html.ps-native-compact #captureScreen:not(.hidden){width:100%!important;max-width:1100px!important;margin:auto!important;padding:8px 12px!important;min-height:calc(100dvh - 44px)!important;display:flex!important;flex-direction:column!important;gap:8px!important;color:#16375d!important;box-sizing:border-box}
html.ps-native-compact #captureScreen .capture-heading,html.ps-native-compact #captureScreen .capture-footer,html.ps-native-compact #captureScreen .step-mini{display:none!important}
html.ps-native-compact #captureScreen .steps{margin:0!important;padding:2px 6px!important;min-height:38px;flex-shrink:0;justify-content:center;flex-wrap:nowrap!important;gap:8px!important}
html.ps-native-compact #captureScreen .step{gap:6px!important;color:#516880!important}
html.ps-native-compact #captureScreen .step span{width:30px!important;height:30px!important;font-size:13px!important}
html.ps-native-compact #captureScreen .step.active span{background:#245da8!important;color:white!important}
html.ps-native-compact #captureScreen .step.done span{background:#12794c!important;color:white!important}
html.ps-native-compact #captureScreen .capture-card{flex:1;min-height:0;padding:12px!important;border-radius:16px!important;background:white!important;border:1px solid #d5e0ed!important;display:flex!important;flex-direction:column!important}
html.ps-native-compact #captureScreen .capture-step:not(.hidden){flex:1;display:flex!important;flex-direction:column!important;gap:8px!important;min-height:0}
html.ps-native-compact #captureScreen .step-heading{margin:0!important}
html.ps-native-compact #captureScreen .step-heading h2{font-size:clamp(18px,3vw,25px)!important;line-height:1.15!important;margin:0 0 3px!important;color:#16375d!important}
html.ps-native-compact #captureScreen .step-heading p{font-size:12px!important;line-height:1.3!important;margin:0!important;color:#516880!important}
html.ps-native-compact #captureScreen .button,html.ps-native-compact #captureScreen .upload-label{min-height:44px!important;padding:8px 12px!important;font-size:13px!important;border-radius:10px!important;white-space:normal!important;text-align:center!important}
html.ps-native-compact #captureScreen .button-primary{background:#245da8!important;color:white!important}
html.ps-native-compact #captureScreen .button-outline{background:#f4f7fb!important;border-color:#d5e0ed!important;color:#16375d!important}
html.ps-native-compact #captureScreen .name-fields{grid-template-columns:repeat(2,minmax(0,1fr))!important;gap:12px!important;margin:0!important}
html.ps-native-compact #captureScreen .hint-card{padding:10px!important;margin:0!important;background:#f4f7fb!important}
html.ps-native-compact #captureScreen #toPhoto,html.ps-native-compact #captureScreen .step-footer{margin-top:auto!important}
html.ps-native-compact #captureScreen .step-footer{position:sticky;bottom:0;background:white;z-index:3;gap:8px!important;padding:4px 0!important;flex-shrink:0}
html.ps-native-compact #captureScreen .step-footer .button-primary{flex:1}
html.ps-native-compact #captureScreen .camera-panel{height:clamp(150px,calc(100dvh - 245px),520px)!important;min-height:0!important;margin:0!important;flex:1;background:#142c49!important}
html.ps-native-compact #captureScreen .camera-buttons,html.ps-native-compact #captureScreen .signature-tools{margin:0!important;gap:6px!important;flex-wrap:wrap!important}
html.ps-native-compact #captureScreen .photo-editor:not(.hidden){display:grid!important;grid-template-columns:minmax(125px,0.8fr) minmax(0,1.2fr);gap:7px 10px!important;padding:8px!important;margin:0!important;background:#f4f7fb!important;align-content:start}
html.ps-native-compact #captureScreen .editor-label,html.ps-native-compact #captureScreen .icao-confirm,html.ps-native-compact #captureScreen .icao-spec-row,html.ps-native-compact #captureScreen .quality-warnings,html.ps-native-compact #captureScreen .editor-hint,html.ps-native-compact #captureScreen #tabletCompare{grid-column:1/-1;margin:0!important}
html.ps-native-compact #captureScreen .photo-preview-wrap{padding:4px!important;margin:0!important;min-width:0}
html.ps-native-compact #captureScreen .photo-preview-wrap canvas{width:auto!important;height:clamp(100px,28dvh,255px)!important;max-width:100%!important;object-fit:contain}
html.ps-native-compact #captureScreen .editor-controls{grid-template-columns:1fr!important;gap:2px!important;align-content:center}
html.ps-native-compact #captureScreen .control-group input{margin:3px 0!important;accent-color:#245da8!important}
html.ps-native-compact #captureScreen .photo-editor>.camera-buttons{grid-column:1/-1}
html.ps-native-compact #captureScreen #tabletCompare canvas{max-height:100px!important;object-fit:contain}
html.ps-native-compact #captureScreen .quality-warnings:not(:empty){padding:6px!important;font-size:11px!important;line-height:1.3!important}
html.ps-native-compact #captureScreen .icao-confirm{padding:6px!important;gap:6px!important}
html.ps-native-compact #captureScreen .icao-confirm small,html.ps-native-compact #captureScreen .editor-hint{font-size:10px!important;line-height:1.3!important}
html.ps-native-compact #captureScreen .signature-frame{flex:1;height:clamp(125px,calc(100dvh - 255px),420px)!important;min-height:125px!important}
html.ps-native-compact #captureScreen .signature-info{padding:6px!important;font-size:11px!important;line-height:1.3!important}
html.ps-native-compact #captureScreen .pending-message,html.ps-native-compact #captureScreen .queued-banner{margin:0!important;padding:6px!important;line-height:1.3!important}
html.ps-native-compact #captureScreen .file-confirm{margin:8px 0!important}
html.ps-native-compact #captureScreen .success-illustration{margin:6px auto!important}
@media(min-width:700px){html.ps-native-compact #captureScreen .photo-editor:not(.hidden){grid-template-columns:minmax(145px,.8fr) minmax(0,1.2fr)}html.ps-native-compact #captureScreen .editor-controls{grid-template-columns:repeat(2,minmax(0,1fr))!important}}
@media(max-width:430px){html.ps-native-compact #captureScreen .name-fields{grid-template-columns:1fr!important}html.ps-native-compact #captureScreen .step strong{font-size:10px!important}}
/* Never clip validation messages or touch targets if the keyboard or a small screen reduces usable height. */
''',encoding='utf-8')
edit(root/'app/build.gradle',[("versionCode 5; versionName '1.0.4'","versionCode 6; versionName '1.0.5'")])
edit(java/'TabletUpdates.java',[('return "1.0.4";','return "1.0.5";')])
print("Tablet-only compact UX candidate prepared")


# Final compact layout refinements validated against the six acquisition states.
p=root/'app/src/main/assets/tablet-capture.css'
with p.open('a',encoding='utf-8') as f:
 f.write('''
html.ps-native-compact #captureScreen .signature-frame{flex:0 0 auto!important;height:clamp(125px,calc(100dvh - 340px),480px)!important}
html.ps-native-compact #captureScreen .icao-spec-row{padding:5px 8px!important;min-height:0!important}
@media (min-width:700px) and (max-height:850px){
 html.ps-native-compact #captureScreen .capture-step[data-page="1"]:has(#photoEditor:not(.hidden)){gap:5px!important}
 html.ps-native-compact #captureScreen .photo-editor:not(.hidden){grid-template-columns:minmax(0,.8fr) minmax(0,1.05fr) minmax(0,1.15fr)!important;grid-template-rows:auto auto auto auto auto;gap:4px 8px!important;align-items:start}
 html.ps-native-compact #captureScreen .editor-label{grid-column:1/-1;grid-row:1}
 html.ps-native-compact #captureScreen .photo-preview-wrap{grid-column:1;grid-row:2/5;align-self:start}
 html.ps-native-compact #captureScreen .photo-preview-wrap canvas{height:clamp(105px,25dvh,200px)!important}
 html.ps-native-compact #captureScreen .editor-controls{grid-column:2;grid-row:2;grid-template-columns:repeat(2,minmax(0,1fr))!important;gap:4px 8px!important}
 html.ps-native-compact #captureScreen .photo-editor>.camera-buttons{grid-column:2;grid-row:3/5;display:grid!important;grid-template-columns:repeat(2,minmax(0,1fr));gap:4px!important;align-items:stretch}
 html.ps-native-compact #captureScreen .photo-editor>.camera-buttons .button{padding:5px!important;font-size:12px!important}
 html.ps-native-compact #captureScreen .photo-editor .control-group label{line-height:1.15!important}
 html.ps-native-compact #captureScreen .quality-warnings{grid-column:3;grid-row:2}
 html.ps-native-compact #captureScreen .icao-spec-row{grid-column:3;grid-row:3;flex-wrap:wrap!important}
 html.ps-native-compact #captureScreen .icao-confirm{grid-column:3;grid-row:4}
 html.ps-native-compact #captureScreen .editor-hint{grid-column:3;grid-row:5}
 html.ps-native-compact #captureScreen #tabletCompare:not(.hidden){grid-column:1;grid-row:5;align-self:start}
 html.ps-native-compact #captureScreen #tabletCompare p{margin:0 0 2px!important;font-size:10px!important;line-height:1.2!important}
 html.ps-native-compact #captureScreen #tabletCompare canvas{max-height:64px!important}
 html.ps-native-compact #captureScreen .photo-editor:has(#tabletCompare:not(.hidden)) .photo-preview-wrap{grid-row:2/3}
 html.ps-native-compact #captureScreen .photo-editor:has(#tabletCompare:not(.hidden)) #tabletCompare{grid-row:3/6}
 html.ps-native-compact #captureScreen .photo-editor:has(#tabletCompare:not(.hidden)) .photo-preview-wrap canvas{height:clamp(85px,18dvh,140px)!important}
}
@media (max-width:699px) and (max-height:950px){
 html.ps-native-compact #captureScreen .photo-editor:has(#tabletCompare:not(.hidden)) .photo-preview-wrap canvas{height:clamp(100px,17dvh,155px)!important}
 html.ps-native-compact #captureScreen #tabletCompare canvas{max-height:68px!important}
 html.ps-native-compact #captureScreen #tabletCompare p{margin:0 0 4px!important;font-size:11px!important}
}
@media (min-width:700px) and (max-height:580px){
 html.ps-native-compact #captureScreen:not(.hidden){padding:5px 10px!important;gap:5px!important}
 html.ps-native-compact #captureScreen .capture-card{padding:8px!important}
 html.ps-native-compact #captureScreen .steps{min-height:32px!important;padding:0 6px!important}
 html.ps-native-compact #captureScreen .photo-editor:not(.hidden){padding:6px!important}
}
''')
# Fit cards based on usable viewport, accounting for page controls and system bars.
edit(java/'MainActivity.java',[('int columns=w>=850?3:w>=480?2:1,rows=h>=780?3:h>=540?2:1;', 'int columns=w>=850?3:w>=480?2:1,rows=h>=780?3:h>=620?2:1;')])
print("Compact layout refinements prepared")


# Final graphical corrections for compact screens. No changes to acquisition code.
p=root/'app/src/main/assets/tablet-capture.css'
with p.open('a',encoding='utf-8') as f:
 f.write('''
/* Final touch and compact-height corrections, tablet only. */
html.ps-native-compact #captureScreen .signature-frame{height:clamp(125px,calc(100dvh - 340px),480px)!important}
html.ps-native-compact #captureScreen .signature-frame canvas{touch-action:none}
html.ps-native-compact #captureScreen .editor-controls input[type=range]{height:24px!important;min-height:24px!important;margin:1px 0!important}
@media (min-width:700px) and (max-height:540px){
 html.ps-native-compact #captureScreen .capture-step[data-page="1"]:has(#photoEditor:not(.hidden)) .step-heading p{display:none!important}
 html.ps-native-compact #captureScreen .capture-step[data-page="1"]:has(#photoEditor:not(.hidden)) .step-heading h2{font-size:18px!important;margin:0!important}
 html.ps-native-compact #captureScreen .capture-step[data-page="1"]:has(#photoEditor:not(.hidden)) .photo-editor{grid-template-columns:minmax(0,.78fr) minmax(0,1.08fr) minmax(0,1.14fr)!important;gap:3px 6px!important}
 html.ps-native-compact #captureScreen .photo-editor .editor-controls{gap:2px 6px!important}
 html.ps-native-compact #captureScreen .photo-editor .control-group label{font-size:11px!important;line-height:1.05!important}
 html.ps-native-compact #captureScreen .photo-editor .icao-confirm small,html.ps-native-compact #captureScreen .editor-hint{font-size:10px!important;line-height:1.12!important}
 html.ps-native-compact #captureScreen .photo-editor .icao-confirm{padding:3px!important;gap:3px!important}
 html.ps-native-compact #captureScreen .photo-editor .icao-spec-row{padding:3px!important;font-size:11px!important}
 html.ps-native-compact #captureScreen .photo-editor .quality-warnings:not(:empty){padding:3px!important;line-height:1.1!important}
 html.ps-native-compact #captureScreen .photo-editor .editor-hint{grid-column:2/4;grid-row:5}
 html.ps-native-compact #captureScreen .photo-editor #tabletCompare:not(.hidden){grid-column:1;grid-row:3/6}
 html.ps-native-compact #captureScreen .photo-editor:has(#tabletCompare:not(.hidden)) .photo-preview-wrap canvas{height:85px!important}
 html.ps-native-compact #captureScreen .photo-editor #tabletCompare canvas{max-height:52px!important}
 html.ps-native-compact #captureScreen .capture-step[data-page="1"]:has(#photoEditor:not(.hidden)) .step-footer{position:static!important;padding:0!important}
}
@media (min-width:700px) and (max-height:540px){html.ps-native-compact #captureScreen .signature-frame{height:clamp(125px,calc(100dvh - 310px),480px)!important}}
''')
edit(root/'app/build.gradle',[("versionCode 6; versionName '1.0.5'","versionCode 7; versionName '1.0.6'")])
edit(java/'TabletUpdates.java',[('return "1.0.5";','return "1.0.6";')])
print("Final compact graphical corrections prepared")


# Tablet-only pen input adapter. Original PC canvas state and JPEG export remain untouched.
assets=root/'app/src/main/assets'
(assets/'signature.js').write_text("(function(){\n 'use strict';\n if(window.top!==window)return;\n const c=document.getElementById('signatureCanvas');\n const page=c&&c.closest('.capture-step[data-page=\"2\"]');\n if(!page||c.dataset.psPenBound==='1'||!window.PointerEvent)return;\n c.dataset.psPenBound='1';\n const heading=page.querySelector('.step-heading p');\n if(heading)heading.textContent='Firma con il pennino nell’area bianca.';\n const tools=page.querySelector('.signature-tools');\n let mode='auto',penSeen=false,active=null,last=null;\n const synthetic=new WeakSet();\n const toggle=document.createElement('button');toggle.type='button';toggle.className='button button-outline ps-pen-mode';\n function refresh(){const strict=mode==='pen'||(mode==='auto'&&penSeen);toggle.textContent=mode==='touch'?'Pennino capacitivo':strict?'Solo pennino attivo':'Pennino: automatico';toggle.setAttribute('aria-label',toggle.textContent+'; tocca per cambiare modalità');toggle.setAttribute('aria-pressed',String(strict));}\n toggle.addEventListener('click',()=>{if(active!==null)return;mode=mode==='auto'?(penSeen?'touch':'pen'):mode==='pen'?'touch':'auto';refresh();});\n if(tools){tools.appendChild(toggle);refresh();}\n function reject(e){e.preventDefault();e.stopImmediatePropagation();}\n function emit(type,source){const ev=new PointerEvent(type,{bubbles:true,cancelable:true,pointerId:source.pointerId,pointerType:source.pointerType,isPrimary:source.isPrimary,clientX:source.clientX,clientY:source.clientY,button:source.button,buttons:source.buttons,pressure:source.pressure});synthetic.add(ev);c.dispatchEvent(ev);}\n function valid(e){return Number.isFinite(e.clientX)&&Number.isFinite(e.clientY);}\n function sample(e){if(!valid(e))return; if(last&&Math.hypot(e.clientX-last.x,e.clientY-last.y)<0.35)return;emit('pointermove',e);last={x:e.clientX,y:e.clientY};}\n c.addEventListener('pointerdown',e=>{if(synthetic.has(e))return;const pen=e.pointerType==='pen';if(pen&&mode==='auto'){penSeen=true;refresh();}const strict=mode==='pen'||(mode==='auto'&&penSeen);if(active!==null||!e.isPrimary||(strict&&!pen)||!valid(e)||(e.button!==0&&e.button!==-1)){reject(e);return;}active=e.pointerId;page.classList.add('ps-pen-writing');last={x:e.clientX,y:e.clientY};},true);\n c.addEventListener('pointermove',e=>{if(synthetic.has(e))return;if(active!==e.pointerId||!valid(e)){reject(e);return;}\n  // Replay a bounded set of real coalesced positions synchronously, in order, then the original event.\n  let samples=[];try{samples=e.getCoalescedEvents?e.getCoalescedEvents():[];}catch(_){}\n  if(samples.length>4){const n=samples.length;samples=[samples[0],samples[Math.floor(n/3)],samples[Math.floor(2*n/3)],samples[n-1]];}\n  for(const p of samples){if(p.pointerId===active&&(p.clientX!==e.clientX||p.clientY!==e.clientY))sample(p);}\n  if(last&&Math.hypot(e.clientX-last.x,e.clientY-last.y)<0.35){reject(e);return;}last={x:e.clientX,y:e.clientY};\n },true);\n function finish(e){if(synthetic.has(e))return;if(active!==e.pointerId){reject(e);return;}if(e.type==='pointerup')sample(e);active=null;last=null;page.classList.remove('ps-pen-writing');}\n c.addEventListener('pointerup',finish,true);c.addEventListener('pointercancel',finish,true);\n c.addEventListener('lostpointercapture',e=>{if(active!==e.pointerId)return;active=null;last=null;page.classList.remove('ps-pen-writing');emit('pointercancel',e);},true);\n})();\n",encoding='utf-8')
(assets/'signature-start.js').write_text("(function(){\n 'use strict';\n if(window.top!==window)return;\n function init(){const c=document.getElementById('signatureCanvas');if(!c||!c.closest('#captureScreen'))return false;try{c.getContext('2d',{desynchronized:true});}catch(_){}return true;}\n if(init())return;\n const observer=new MutationObserver(()=>{if(init())observer.disconnect();});\n observer.observe(document,{subtree:true,childList:true});\n document.addEventListener('DOMContentLoaded',()=>{init();observer.disconnect();},{once:true});\n})();\n",encoding='utf-8')
with (assets/'tablet-capture.css').open('a',encoding='utf-8') as f:
 f.write("\n/* Stylus-only presentation; legacy export and all practice actions remain unchanged. */\nhtml.ps-native-compact #captureScreen .signature-frame{touch-action:none;overscroll-behavior:contain;user-select:none;-webkit-user-select:none;border:2px solid #c3d4e8!important;background:#fff!important}\nhtml.ps-native-compact #captureScreen #signatureCanvas{touch-action:none;user-select:none;-webkit-user-select:none;cursor:crosshair}\nhtml.ps-native-compact #captureScreen .signature-tools{justify-content:flex-end;gap:8px!important;flex-wrap:wrap!important}\nhtml.ps-native-compact #captureScreen .signature-tools .button{min-height:44px!important}\nhtml.ps-native-compact #captureScreen .ps-pen-mode{margin-right:auto;order:-1;font-size:12px!important}\nhtml.ps-native-compact #captureScreen .ps-pen-mode[aria-pressed=\"true\"]{background:#e5effb!important;border-color:#245da8!important;color:#16375d!important}\nhtml.ps-native-compact #captureScreen .capture-step[data-page=\"2\"] .step-footer{border-top:1px solid #d5e0ed;padding-top:6px!important}\n@media (min-width:700px) and (max-height:540px){html.ps-native-compact #captureScreen .capture-step[data-page=\"2\"] .signature-frame{height:clamp(125px,calc(100dvh - 310px),520px)!important}}\n\nhtml.ps-native-compact #captureScreen .signature-frame{height:clamp(125px,calc(100dvh - 340px),520px)!important}\nhtml.ps-native-compact #captureScreen .ps-pen-writing .signature-tools,html.ps-native-compact #captureScreen .ps-pen-writing .step-footer{pointer-events:none}\n")

p=java/'MainActivity.java'
edit(p,[
('web=new WebView(this);bindDraftVault(web,pc);','web=new WebView(this);bindDraftVault(web,pc);installPenStart(web,pc);'),
(' private void applyCaptureStyle(WebView w){',''' private String penAsset(String name)throws IOException{
  try(InputStream in=getAssets().open(name);ByteArrayOutputStream out=new ByteArrayOutputStream()){
   byte[] buffer=new byte[4096];int n;while((n=in.read(buffer))!=-1)out.write(buffer,0,n);
   return new String(out.toByteArray(),StandardCharsets.UTF_8);
  }
 }
 private void installPenStart(WebView view,Pc pc){
  try{if(androidx.webkit.WebViewFeature.isFeatureSupported(androidx.webkit.WebViewFeature.DOCUMENT_START_SCRIPT))
   androidx.webkit.WebViewCompat.addDocumentStartJavaScript(view,penAsset("signature-start.js"),Collections.singleton(pc.origin()));}
  catch(IOException|RuntimeException ignored){}
 }
 private void applyCaptureStyle(WebView w){'''),
('s.textContent="+JSONObject.quote(css)+";})()",null);','s.textContent="+JSONObject.quote(css)+";})()",null);\n   w.evaluateJavascript(penAsset("signature.js"),null);')
])
edit(root/'app/build.gradle',[("versionCode 7; versionName '1.0.6'","versionCode 8; versionName '1.0.7'")])
edit(java/'TabletUpdates.java',[('return "1.0.6";','return "1.0.7";')])
print("Tablet-only stylus adapter prepared")


# Tablet-only stable single-host pairing and visible update controls; no Windows changes.
p=java/'MainActivity.java'
s=p.read_text(encoding='utf-8')
def once108(old,new):
 global s
 assert s.count(old)==1,old
 s=s.replace(old,new,1)
once108('private Pc active; private int generation=0; private boolean verified=false;', 'private Pc active; private int generation=0; private boolean verified=false; private boolean connecting=false, retryPending=false, initialPageLoaded=false;')
once108('loadSaved(); cleanCaptureCache();showHome();new Handler(Looper.getMainLooper()).postDelayed(()->{if(!isFinishing()&&active==null)updates.check(true,()->active==null&&!isFinishing());},1200);','loadSaved(); cleanCaptureCache();Pc last=preferredPc();if(last!=null)connect(last);else showHome();new Handler(Looper.getMainLooper()).postDelayed(()->{if(foreground&&!isFinishing()&&active==null)updates.check(true,()->foreground&&active==null&&!isFinishing());},1200);')
once108('if(active!=null){Button change=new Button(this);change.setText("Cambia PC");styleButton(change,false);change.setOnClickListener(v->confirmHome());bar.addView(change);}', 'if(active!=null){Button update=secondary("Aggiornamenti · v"+updates.version(),this::requestUpdate);update.setContentDescription("Controlla aggiornamenti, versione "+updates.version());bar.addView(update);Button settings=secondary("⋯",this::toolsMenu);settings.setContentDescription("Strumenti");bar.addView(settings,new LinearLayout.LayoutParams(dp(48),dp(48)));}')
once108('private void confirmHome(){new AlertDialog.Builder(this).setTitle("Cambiare postazione?").setMessage("Le acquisizioni non ancora inviate possono andare perse.").setNegativeButton("Annulla",null).setPositiveButton("Cambia PC",(d,w)->showHome()).show();}', '''private Pc preferredPc(){
  String host=prefs.getString("preferred-host","");
  if(host.isEmpty()&&saved.length()==1)host=saved.keys().next();
  JSONObject o=saved.optJSONObject(host);
  if(o==null)return null;
  String pin=o.optString("pin"),token=o.optString("token");
  if(!lanHost(host)||pin.length()!=64||token.length()<20)return null;
  return new Pc(host,pin,token,o.optString("keyPin"));
 }
 private void rememberPc(Pc pc){if(saved.optJSONObject(pc.host)!=null)prefs.edit().putString("preferred-host",pc.host).apply();}
 private void requestUpdate(){
  if(!foreground||isFinishing())return;
  if(active==null){updates.check(false,()->foreground&&!isFinishing());return;}
  new AlertDialog.Builder(this).setTitle("Aggiornamenti · v"+updates.version()).setMessage("Termina e invia eventuali pratiche aperte prima di installare un aggiornamento. Il collegamento verrà ripristinato automaticamente.").setNegativeButton("Annulla",null).setPositiveButton("Controlla",(d,w)->updates.check(false,()->foreground&&!isFinishing())).show();
 }
 private void confirmHome(){new AlertDialog.Builder(this).setTitle("Gestione collegamento").setMessage("Usa questa funzione solo per una nuova associazione. Le acquisizioni non inviate potrebbero andare perse.").setNegativeButton("Annulla",null).setPositiveButton("Gestisci",(d,w)->showHome()).show();}''')
once108('private void toolsMenu(){new AlertDialog.Builder(this).setTitle("Strumenti").setItems(new String[]{"Diagnostica","Modalità tablet dedicato","Controlla aggiornamenti"},(d,i)->{if(i==0)diagnostics();else if(i==1)toggleDedicated();else updates.check(false,()->active==null&&!isFinishing());}).setNegativeButton("Chiudi",null).show();}', '''private void toolsMenu(){String[] items=active==null?new String[]{"Diagnostica","Modalità tablet dedicato","Controlla aggiornamenti"}:new String[]{"Diagnostica","Modalità tablet dedicato","Controlla aggiornamenti","Gestione collegamento"};new AlertDialog.Builder(this).setTitle("Strumenti · v"+updates.version()).setItems(items,(d,i)->{if(i==0)diagnostics();else if(i==1)toggleDedicated();else if(i==2)requestUpdate();else confirmHome();}).setNegativeButton("Chiudi",null).show();}''')
once108('private void showHome(){stopMonitor();indicators.clear();generation++;verified=false;stopWeb();active=null;shell();drawHome();}', 'private void showHome(){stopMonitor();indicators.clear();generation++;verified=false;connecting=false;retryPending=false;stopWeb();active=null;shell();drawHome();}')
once108('saved.remove(pc.host);persist();showHome();','saved.remove(pc.host);if(pc.host.equals(prefs.getString("preferred-host","")))prefs.edit().remove("preferred-host").apply();persist();showHome();')
once108('stopMonitor();int seq=++generation;stopWeb();verified=false;active=pc;shell();','stopMonitor();int seq=++generation;connecting=true;retryPending=false;initialPageLoaded=false;stopWeb();verified=false;active=pc;shell();')
once108('active=ready;try{saveVerifiedPc(ready);}catch(Exception ignored){}verified=true;', 'active=ready;connecting=false;retryPending=false;try{saveVerifiedPc(ready);rememberPc(ready);}catch(Exception ignored){}verified=true;')
a=s.index('status.setText("Collegamento non riuscito.')
b=s.index('}});}}).start();}',a)
s=s[:a]+'''connecting=false;
 boolean temporary=temporaryNetworkFailure(e);
 retryPending=temporary;
 status.setText(temporary?"PC temporaneamente non disponibile. Riconnessione automatica in corso…":"Collegamento da verificare. Apri Strumenti → Gestione collegamento se occorre un nuovo QR.");
 body.addView(button("Riprova ora",()->connect(pc)));
 if(temporary)scheduleReconnect(pc,seq,attempt);
 '''+s[b+1:]
once108('private boolean sameOrigin(String raw,Pc pc)', '''private void scheduleReconnect(Pc pc,int seq,int attempt){
  if(!foreground||isFinishing()||!retryPending)return;
  int wait=5000*(1<<Math.min(3,attempt));
  monitor.postDelayed(()->{if(foreground&&!isFinishing()&&seq==generation&&active==pc&&!verified&&!connecting&&retryPending)connect(pc,Math.min(3,attempt+1));},wait);
 }
 private boolean sameOrigin(String raw,Pc pc)''')
once108('w.destroy();showHome();Toast.makeText(MainActivity.this,"Sessione chiusa: ricollega il PC.",Toast.LENGTH_LONG).show();','w.destroy();connect(pc);Toast.makeText(MainActivity.this,"Ripristino della sessione in corso.",Toast.LENGTH_LONG).show();')
once108('if(verified&&active==pc&&web==w&&sameOrigin(url,pc))applyCaptureStyle(w);','if(verified&&active==pc&&web==w&&sameOrigin(url,pc)&&!failureDialog){initialPageLoaded=true;applyCaptureStyle(w);}')
once108('if(web!=w||active!=pc||failureDialog||isFinishing())return;failureDialog=true;', 'if(web!=w||active!=pc||failureDialog||isFinishing())return;failureDialog=true;if(!initialPageLoaded&&foreground){verified=false;retryPending=true;failureDialog=false;scheduleReconnect(pc,generation,0);return;}')
once108('@Override public void onBackPressed(){if(active!=null)confirmHome();else super.onBackPressed();}', '@Override public void onBackPressed(){if(active!=null)moveTaskToBack(true);else super.onBackPressed();}')
once108('foreground=true;if(updates!=null)updates.resume();startMonitor();','foreground=true;if(updates!=null)updates.resume();if(active!=null&&!verified&&!connecting&&retryPending)scheduleReconnect(active,generation,0);startMonitor();')
once108('w.evaluateJavascript(penAsset("signature.js"),null);','w.evaluateJavascript(penAsset("signature.js"),null);\n   w.evaluateJavascript(penAsset("photo-background.js"),null);')
once108('PatenteStudioAndroid/1.0.3','PatenteStudioAndroid/1.0.8')
p.write_text(s,encoding='utf-8')
edit(java/'TabletUpdates.java',[
 ('return "1.0.7";','return "1.0.8";'),
 ('get("android-update.json")','get("android-update.json?ts="+System.currentTimeMillis())'),
 ('c.setRequestProperty("Cache-Control","no-cache");','c.setRequestProperty("Cache-Control","no-cache, no-store, max-age=0");c.setRequestProperty("Pragma","no-cache");'),
 ('if(busy||closed)return;busy=true;if(!silent)','if(closed)return;if(busy){if(!silent)message("Aggiornamenti","Un controllo o download è già in corso.");return;}busy=true;if(!silent)')
])
edit(root/'app/build.gradle',[("versionCode 8; versionName '1.0.7'","versionCode 9; versionName '1.0.8'")])

(assets/'photo-background.js').write_text("(()=>{\n'use strict';\nif(window.top!==window||!document.getElementById('photoEditor'))return;\nconst engine=window.PSLocalPhoto;\nif(!engine||engine.psTablet108||typeof engine.segmenter!=='function'||typeof engine.advanced!=='function')return;\nconst base=engine.advanced.bind(engine);\nconst clamp=(v,a,b)=>Math.max(a,Math.min(b,v));\nconst smooth=t=>{t=clamp(t,0,1);return t*t*(3-2*t);};\nfunction improved(src,result){\n const w=src.width,h=src.height,N=w*h;\n if(!w||!h||N>2000000||!result.confidenceMasks||result.confidenceMasks.length!==6)throw Error('Maschera AI non valida.');\n const maps=result.confidenceMasks.map(m=>({w:m.width,h:m.height,d:new Float32Array(m.getAsFloat32Array())}));\n if(maps.some(m=>!m.w||!m.h||m.d.length!==m.w*m.h))throw Error('Maschera AI incompleta.');\n function interp(m,x,y){\n  const px=clamp((x+.5)*m.w/w-.5,0,m.w-1),py=clamp((y+.5)*m.h/h-.5,0,m.h-1);\n  const x0=Math.floor(px),y0=Math.floor(py),x1=Math.min(x0+1,m.w-1),y1=Math.min(y0+1,m.h-1),tx=px-x0,ty=py-y0;\n  return (m.d[y0*m.w+x0]*(1-tx)+m.d[y0*m.w+x1]*tx)*(1-ty)+(m.d[y1*m.w+x0]*(1-tx)+m.d[y1*m.w+x1]*tx)*ty;\n }\n const c=document.createElement('canvas');c.width=w;c.height=h;\n const ctx=c.getContext('2d',{willReadFrequently:true});ctx.drawImage(src,0,0);\n const im=ctx.getImageData(0,0,w,h),d=im.data;\n const risk=document.createElement('canvas');risk.width=w;risk.height=h;\n const rc=risk.getContext('2d'),ri=rc.createImageData(w,h);\n const strength=new Float32Array(N),protect=new Uint8Array(N);\n let faceN=0,personN=0,removed=0,uncertain=0,weakHair=0;\n for(let y=0;y<h;y++)for(let x=0;x<w;x++){\n  const i=y*w+x,bg=interp(maps[0],x,y),hair=interp(maps[1],x,y),skin=interp(maps[2],x,y),face=interp(maps[3],x,y),cloth=interp(maps[4],x,y),other=interp(maps[5],x,y);\n  if(![bg,hair,skin,face,cloth,other].every(Number.isFinite))throw Error('Confidenza AI non valida.');\n  if(face>.5)faceN++;\n  if(Math.max(hair,skin,face,cloth,other)>.35)personN++;\n  // Do not brighten subject pixels, including light jackets and collars.\n  if(hair>=.12||skin>=.16||face>=.10||cloth>=.16||other>=.22){protect[i]=1;continue;}\n  strength[i]=smooth((bg-.72)/.21);\n  if(hair>.06)strength[i]*=1-smooth((hair-.06)/.06);\n  if(cloth>.08)strength[i]*=1-smooth((cloth-.08)/.08);\n }\n if(faceN/N<.005||personN/N<.04)throw Error('Persona non rilevata con sufficiente affidabilità.');\n for(let y=0;y<h;y++)for(let x=0;x<w;x++){\n  const i=y*w+x,k=i*4;\n  if(protect[i])continue;\n  let a=strength[i];\n  // Feather only toward confidently classified background. Never touch protected pixels.\n  const neighbor=Math.min(a,x?strength[i-1]:a,x<w-1?strength[i+1]:a,y?strength[i-w]:a,y<h-1?strength[i+w]:a);\n  if(a<.999||neighbor<.5)a=Math.min(a,(a*3+neighbor)/4);\n  removed+=a;\n  if(a>.02&&a<.98){uncertain++;ri.data[k]=243;ri.data[k+1]=160;ri.data[k+2]=48;ri.data[k+3]=180;}\n  for(let j=0;j<3;j++)d[k+j]=Math.round(d[k+j]*(1-a)+255*a);\n }\n if(removed/N<.018||removed/N>.85)throw Error('Separazione non affidabile: conserva la fotografia originale.');\n ctx.putImageData(im,0,0);rc.putImageData(ri,0,0);\n return {canvas:c,risk,ratio:uncertain/N,removed:removed/N,weakHair,engine:'ai'};\n}\nengine.advanced=async function(src,face,profile,onStatus=()=>{}){\n if(!src||!face)throw Error('Verifica prima che il volto sia rilevato e il ritaglio corretto.');\n let model;\n try{onStatus('Caricamento AI locale…');model=await engine.segmenter();}\n catch(e){onStatus('AI non disponibile: pulizia prudente.');return base(src,face,'gentle',onStatus);}\n onStatus('Sfondo bianco: protezione di capelli, viso e vestiti…');\n const r=model.segment(src);\n try{return improved(src,r);}finally{r.close?.();}\n};\nengine.psTablet108=true;\nconst clean=document.getElementById('tabletClean'),original=document.getElementById('tabletOriginal');\nif(clean)clean.textContent='Rimuovi sfondo';\nif(original)original.textContent='Usa originale';\n})();",encoding='utf-8')
print("Tablet 1.0.8 pairing, updates and local background adapter prepared")


# Tablet 1.0.9: visible non-modal update notice, authenticated link monitor, stable native heartbeat ID.
p=java/'MainActivity.java'
s=p.read_text(encoding='utf-8')
def once109(old,new):
 global s
 assert s.count(old)==1,old
 s=s.replace(old,new,1)
once109('private LinearLayout root, body; private WebView web; private TextView status;', '''private LinearLayout root, body; private WebView web; private TextView status, linkBadge;
 private Button updateButton; private String newerVersion="";
 private boolean linkProbe=false; private int linkHealth=0; private long lastUpdatePoll=0;''')
once109('bar.addView(title,new LinearLayout.LayoutParams(0,dp(48),1));if(active!=null){Button update=secondary("Aggiornamenti · v"+updates.version(),this::requestUpdate);update.setContentDescription("Controlla aggiornamenti, versione "+updates.version());bar.addView(update);', '''title.setSingleLine(true);title.setEllipsize(android.text.TextUtils.TruncateAt.END);title.setTextSize(18);bar.addView(title,new LinearLayout.LayoutParams(0,dp(48),1));linkBadge=null;updateButton=null;if(active!=null){linkBadge=label("● Verifica",12);linkBadge.setSingleLine(true);linkBadge.setPadding(dp(6),0,dp(6),0);bar.addView(linkBadge);renderLink();updateButton=secondary(newerVersion.isEmpty()?"v"+updates.version():"Aggiorna "+newerVersion,this::requestUpdate);updateButton.setContentDescription("Controlla aggiornamenti, versione "+updates.version());bar.addView(updateButton);''')
once109('private void stopMonitor(){monitor.removeCallbacks(refreshTask);refreshId++;}', '''private void renderLink(){if(linkBadge==null)return;linkBadge.setText(linkHealth==1?"● Online":linkHealth==2?"● Offline":linkHealth==3?"● Verifica QR":"● Verifica");linkBadge.setTextColor(linkHealth==1?0xffa4efc6:linkHealth==2?0xffffb4ae:linkHealth==3?0xffffd18a:Color.WHITE);}
 private void setLink(int value){linkHealth=value;renderLink();}
 private String stableDeviceId(){String id=prefs.getString("native-device-id","");if(!id.matches("[a-f0-9]{32}")){id=java.util.UUID.randomUUID().toString().replace("-","");prefs.edit().putString("native-device-id",id).apply();}return id;}
 private final Runnable linkedTask=new Runnable(){public void run(){
  if(!foreground||isFinishing())return;
  long now=SystemClock.elapsedRealtime();
  if(lastUpdatePoll==0||now-lastUpdatePoll>=900000){lastUpdatePoll=now;updates.pollVersion(v->{newerVersion=v;if(updateButton!=null){updateButton.setText(v.isEmpty()?"v"+updates.version():"Aggiorna "+v);updateButton.setContentDescription(v.isEmpty()?"Controlla aggiornamenti":"Aggiornamento disponibile "+v);}});}
  Pc pc=active;int seq=generation;
  if(pc!=null&&verified&&!linkProbe){linkProbe=true;probes.execute(()->{
   int health;try{preflight(pc,3500);health=1;}catch(Exception e){health=temporaryNetworkFailure(e)?2:3;}
   final int result=health;runOnUiThread(()->{linkProbe=false;if(seq!=generation||active!=pc||!foreground||isFinishing())return;int prior=linkHealth;setLink(result);if(prior==2&&result==1&&web!=null&&initialPageLoaded){web.evaluateJavascript("window.dispatchEvent(new Event('online'))",null);}});
  });}
  monitor.postDelayed(this,20000);
 }};
 private void stopMonitor(){monitor.removeCallbacks(refreshTask);refreshId++;}''')
once109('loadSaved(); cleanCaptureCache();Pc last=preferredPc();if(last!=null)connect(last);else showHome();new Handler(Looper.getMainLooper()).postDelayed(()->{if(foreground&&!isFinishing()&&active==null)updates.check(true,()->foreground&&active==null&&!isFinishing());},1200);','loadSaved(); cleanCaptureCache();Pc last=preferredPc();if(last!=null)connect(last);else showHome();')
once109('connecting=true;retryPending=false;initialPageLoaded=false;stopWeb();verified=false;active=pc;shell();','connecting=true;retryPending=false;initialPageLoaded=false;stopWeb();verified=false;active=pc;setLink(0);shell();')
once109('verified=true;if(!ready.host.equals(pc.host))','verified=true;setLink(1);if(!ready.host.equals(pc.host))')
once109('retryPending=temporary;\n status.setText','retryPending=temporary;setLink(temporary?2:3);\n status.setText')
once109('web.loadUrl(pc.origin()+"/#pair="+pc.token);','web.loadUrl(pc.origin()+"/#pair="+Uri.encode(pc.token)+"&client=android&device="+stableDeviceId()+"&version="+Uri.encode(updates.version()));')
once109('PatenteStudioAndroid/1.0.8','PatenteStudioAndroid/1.0.9')
once109('failureDialog=true;if(!initialPageLoaded&&foreground)','failureDialog=true;setLink(2);if(!initialPageLoaded&&foreground)')
once109('foreground=true;if(updates!=null)updates.resume();','foreground=true;monitor.removeCallbacks(linkedTask);monitor.post(linkedTask);if(updates!=null)updates.resume();')
once109('foreground=false;stopMonitor();super.onPause();','foreground=false;monitor.removeCallbacks(linkedTask);stopMonitor();super.onPause();')
once109('foreground=false;stopMonitor();probes.shutdownNow();','foreground=false;monitor.removeCallbacks(linkedTask);stopMonitor();probes.shutdownNow();')
# Always show update availability at home, too; preserve the existing grid.
once109('foot.addView(secondary("Strumenti",this::toolsMenu));panel.addView(foot);','updateButton=secondary(newerVersion.isEmpty()?"Aggiornamenti":"Aggiorna "+newerVersion,this::requestUpdate);foot.addView(updateButton);foot.addView(secondary("Strumenti",this::toolsMenu));panel.addView(foot);')
p.write_text(s,encoding='utf-8')
edit(java/'TabletUpdates.java',[
 ('return "1.0.8";','return "1.0.9";'),
 ('void check(){check(false,()->true);}', '''private boolean polling=false;
 void pollVersion(java.util.function.Consumer<String> notice){
  if(closed||busy||polling)return;polling=true;
  new Thread(()->{try{JSONObject m=manifest();String v=m.getString("version");String name=m.getString("file");String sha=m.getString("sha256");long size=m.getLong("size");int code=m.getInt("versionCode");
   if(!v.matches("[0-9]+\\\\.[0-9]+\\\\.[0-9]+")||!name.equals("PatenteStudio-Tablet-"+v+".apk")||!sha.matches("[a-fA-F0-9]{64}")||size<1||size>MAX)throw new IOException("Indice non valido");
   String latest=code>installed().versionCode?v:"";ui(()->{polling=false;notice.accept(latest);});
  }catch(Exception e){ui(()->polling=false);}}).start();
 }
 void check(){check(false,()->true);}''')
])
# Restore single-face gate from PC 0.9.2; optimize mask interpolation without changing thresholds.
p=assets/'photo-background.js'
s=p.read_text(encoding='utf-8')
a=s.index(' function interp('); b=s.index(' const c=document.createElement',a)
s=s[:a]+''' // Cache coordinate transforms per mask size; eliminate per-pixel allocation.
 const axes=new Map();
 for(const m of maps){
  const key=m.w+'x'+m.h;
  if(!axes.has(key)){
   const x0=new Int32Array(w),x1=new Int32Array(w),tx=new Float32Array(w),y0=new Int32Array(h),y1=new Int32Array(h),ty=new Float32Array(h);
   for(let x=0;x<w;x++){const q=clamp((x+.5)*m.w/w-.5,0,m.w-1);x0[x]=Math.floor(q);x1[x]=Math.min(x0[x]+1,m.w-1);tx[x]=q-x0[x];}
   for(let y=0;y<h;y++){const q=clamp((y+.5)*m.h/h-.5,0,m.h-1);y0[y]=Math.floor(q)*m.w;y1[y]=Math.min(Math.floor(q)+1,m.h-1)*m.w;ty[y]=q-Math.floor(q);}
   axes.set(key,{x0,x1,tx,y0,y1,ty});
  }
  m.a=axes.get(key);
 }
 function interp(m,x,y){
  const a=m.a,i=a.x0[x],j=a.x1[x],u=a.y0[y],v=a.y1[y],tx=a.tx[x],ty=a.ty[y],d=m.d;
  return (d[u+i]*(1-tx)+d[u+j]*tx)*(1-ty)+(d[v+i]*(1-tx)+d[v+j]*tx)*ty;
 }
'''+s[b:]
assert '[bg,hair,skin,face,cloth,other].every(Number.isFinite)' in s
s=s.replace('[bg,hair,skin,face,cloth,other].every(Number.isFinite)','(Number.isFinite(bg)&&Number.isFinite(hair)&&Number.isFinite(skin)&&Number.isFinite(face)&&Number.isFinite(cloth)&&Number.isFinite(other))')
s=s.replace('if(hair>.06)strength[i]*=1-smooth((hair-.06)/.06);','if(hair>.06){weakHair++;strength[i]*=1-smooth((hair-.06)/.06);}')
s=s.replace('if(!src||!face)throw Error(\'Verifica prima che il volto sia rilevato e il ritaglio corretto.\');','''if(!src||!face)throw Error('Verifica prima che il volto sia rilevato e il ritaglio corretto.');
 if(typeof engine.detectFace!=='function')return base(src,face,'gentle',onStatus);
 onStatus('Verifica del volto nel ritaglio…');
 const detected=await engine.detectFace(src);
 if(!detected||detected.count!==1||!detected.face)throw Error('È necessario un solo volto rilevato con sicurezza. Conserva l’originale o correggi il ritaglio.');
 face=detected.face;''')
s=s.replace('weakHair,engine:', 'weakHair:weakHair/N,engine:')
p.write_text(s,encoding='utf-8')
edit(root/'app/build.gradle',[("versionCode 9; versionName '1.0.8'","versionCode 10; versionName '1.0.9'")])
print("Tablet 1.0.9 prepared")


# Isolated layout-only hotfix from production 1.0.9. Keep experimental 1.0.11 outbox separate.
import hashlib
layout=(Path(__file__).parent/'photo-layout-portrait-landscape.css').read_bytes()
assert hashlib.sha256(layout).hexdigest()=='73714864d3592aaf23d2fe30c14f5b1643a0f4d4733d75520d25575e448a79fc'
with (assets/'tablet-capture.css').open('ab') as f:f.write(b'\n'+layout)
edit(java/'MainActivity.java',[('PatenteStudioAndroid/1.0.9','PatenteStudioAndroid/1.0.12')])
edit(java/'TabletUpdates.java',[('return "1.0.9";','return "1.0.12";')])
edit(root/'app/build.gradle',[("versionCode 10; versionName '1.0.9'","versionCode 13; versionName '1.0.12'")])
print("Tablet layout-only hotfix 1.0.12, benchmarked CSS verified")

# 1.0.13 candidate on isolated stable 1.0.12 base; no outbox or PC changes.
# No production feed, PC, signature, or version changes.
p=assets/'photo-background.js'
s=p.read_text(encoding='utf-8')
def photo_once(a,b):
 global s
 assert s.count(a)==1,a
 s=s.replace(a,b,1)
photo_once('function improved(src,result){','function validFace(f){return !!f&&[f.x,f.y,f.w,f.h].every(Number.isFinite)&&f.x>=0&&f.y>=0&&f.w>=.12&&f.h>=.15&&f.x+f.w<=1&&f.y+f.h<=1;}\nfunction improved(src,result,box){')
photo_once('if(!w||!h||N>2000000||!result.confidenceMasks||result.confidenceMasks.length!==6)', 'if(!Number.isInteger(w)||!Number.isInteger(h)||w<1||h<1||N>2000000||!validFace(box)||!result?.confidenceMasks||result.confidenceMasks.length!==6)')
photo_once('''const maps=result.confidenceMasks.map(m=>({w:m.width,h:m.height,d:new Float32Array(m.getAsFloat32Array())}));
 if(maps.some(m=>!m.w||!m.h||m.d.length!==m.w*m.h))throw Error('Maschera AI incompleta.');''', '''const maps=result.confidenceMasks.map(m=>{
  if(!m||!Number.isInteger(m.width)||!Number.isInteger(m.height)||m.width<1||m.height<1||m.width*m.height>2000000)throw Error('Dimensione maschera non valida.');
  const raw=m.getAsFloat32Array();if(raw.length!==m.width*m.height)throw Error('Maschera AI incompleta.');
  for(const v of raw)if(!Number.isFinite(v)||v<-.00001||v>1.00001)throw Error('Confidenza AI non valida.');
  return {w:m.width,h:m.height,d:new Float32Array(raw)};
 });''')
photo_once('let faceN=0,personN=0,removed=0,uncertain=0,weakHair=0;', '''let faceN=0,faceOverlap=0,personN=0,removed=0,uncertain=0,weakHair=0;
 const left=box.x*w,right=(box.x+box.w)*w,top=box.y*h,bottom=(box.y+box.h)*h;
 const center=(left+right)/2,cy=(top+bottom)/2,rx=(right-left)*.55,ry=(bottom-top)*.55;''')
photo_once('if(face>.5)faceN++;','if(face>.5){faceN++;if(x+.5>=left&&x+.5<=right&&y+.5>=top&&y+.5<=bottom)faceOverlap++;}')
photo_once('if(hair>=.12||skin>=.16||face>=.10||cloth>=.16||other>=.22)', 'if(((x+.5-center)/rx)**2+((y+.5-cy)/ry)**2<=1||hair>=.10||skin>=.14||face>=.08||cloth>=.13||other>=.18)')
photo_once("if(faceN/N<.005||personN/N<.04)throw Error('Persona non rilevata con sufficiente affidabilità.');", """if(faceN/N<.005||personN/N<.04||faceOverlap/faceN<.5)throw Error('Volto e maschera AI non coerenti: conserva l’originale.');
 // Only modify background reachable from the perimeter through confident background.
 // Do not fill holes inside the person, even if the AI calls them background.
 const reachable=new Uint8Array(N),queue=new Int32Array(N);let start=0,end=0;
 function add(i){if(!reachable[i]&&!protect[i]&&strength[i]>.02){reachable[i]=1;queue[end++]=i;}}
 for(let x=0;x<w;x++){add(x);add((h-1)*w+x);}
 for(let y=0;y<h;y++){add(y*w);add(y*w+w-1);}
 while(start<end){const i=queue[start++],x=i%w;if(x>0)add(i-1);if(x<w-1)add(i+1);if(i>=w)add(i-w);if(i<N-w)add(i+w);}
 for(let i=0;i<N;i++)if(!reachable[i])strength[i]=0;""")
photo_once('if(protect[i])continue;', 'if(protect[i]||!reachable[i])continue;')
photo_once("if(typeof engine.detectFace!=='function')return base(src,face,'gentle',onStatus);", "if(typeof engine.detectFace!=='function')throw Error('Rilevatore volto non disponibile: conserva l’originale.');")
photo_once('if(!detected||detected.count!==1||!detected.face)', 'if(!detected||detected.count!==1||!validFace(detected.face))')
photo_once("catch(e){onStatus('AI non disponibile: pulizia prudente.');return base(src,face,'gentle',onStatus);}", "catch(e){throw Error('AI non disponibile: conserva l’originale o riprova.');}")
photo_once('return improved(src,r);','return improved(src,r,face);')
photo_once('const base=engine.advanced.bind(engine);\n','')

photo_once('if(((x+.5-center)/rx)**2+((y+.5-cy)/ry)**2<=1||hair>=.10','if((x+.5>=left-(right-left)*.08&&x+.5<=right+(right-left)*.08&&y+.5>=top-(bottom-top)*.08&&y+.5<=bottom+(bottom-top)*.08)||((x+.5-center)/rx)**2+((y+.5-cy)/ry)**2<=1||hair>=.10')
frame=(Path(__file__).parent/'photo-frame-113.js').read_text(encoding='utf-8')
photo_once('engine.advanced=async function',frame+'const runAdvanced=async function')
photo_once(''' const r=model.segment(src);
 try{return improved(src,r,face);}finally{r.close?.();}''',''' const r=model.segment(src);let frame;
 try{frame=planFrame(src.width,src.height,face,r);if(!frame)return improved(src,r,face);}finally{r.close?.();}
 onStatus('Ritaglio più stretto: controllo nuovamente volto e capelli…');
 const c=document.createElement('canvas');c.width=src.width;c.height=src.height;
 const g=c.getContext('2d',{alpha:false});g.imageSmoothingEnabled=true;g.imageSmoothingQuality='high';
 g.drawImage(src,frame.x,frame.y,frame.w,frame.h,0,0,c.width,c.height);
 const predicted={x:(face.x*src.width-frame.x)/frame.w,y:(face.y*src.height-frame.y)/frame.h,w:face.w*src.width/frame.w,h:face.h*src.height/frame.h};
 const checked=verifyFrame(await engine.detectFace(c),predicted);
 const rr=model.segment(c);try{return improved(c,rr,checked);}finally{rr.close?.();}''')
photo_once('engine.psTablet108=true;','engine.advanced=runAdvanced;\nengine.psTablet108=true;')
photo_once("clean.textContent='Rimuovi sfondo'","clean.textContent='Ritaglio e sfondo'")
assert hashlib.sha256(s.encode('utf-8')).hexdigest()=='69cb316167351ac6f1bb9c56f910134a7b0736c959243cb66a16dabbfbdae1ef','Candidate photo asset differs from tested file'
p.write_text(s,encoding='utf-8')
edit(java/'MainActivity.java',[('PatenteStudioAndroid/1.0.12','PatenteStudioAndroid/1.0.13')])
edit(java/'TabletUpdates.java',[('return "1.0.12";','return "1.0.13";')])
edit(root/'app/build.gradle',[("versionCode 13; versionName '1.0.12'","versionCode 14; versionName '1.0.13'")])
print("Tablet 1.0.13 candidate: tested photographic adapter, stable layout preserved")


# Additional full-resolution and adversarial regression fixes, same unpublished 1.0.13.
p=assets/'photo-background.js'
s=p.read_text(encoding='utf-8')
photo_once('let faceN=0,faceOverlap=0,personN=0,removed=0,uncertain=0,weakHair=0;', 'let faceN=0,faceOverlap=0,personN=0,removed=0,uncertain=0,weakHair=0,conflicts=0;')
photo_once('if(face>.5){faceN++;','if(bg>.85&&Math.max(hair,skin,face,cloth,other)>.5)conflicts++;\n  if(face>.5){faceN++;')
photo_once('if(faceN/N<.005||personN/N<.04||faceOverlap/faceN<.5)',"if(conflicts/N>.005)throw Error('Maschere AI contraddittorie: conserva l’originale e riprova.');\n if(faceN/N<.005||personN/N<.04||faceOverlap/faceN<.5)")
photo_once('if(f.w>=.34&&f.h>=.35)return null;',"""if(Math.abs((W/H)/(260/315)-1)>.01)throw Error('Formato del ritaglio non valido.');
 if(f.w>=.34&&f.h>=.35){
  if(Math.min(f.x,f.y,1-f.x-f.w,1-f.y-f.h)<.015)throw Error('Volto troppo vicino al bordo: correggi il ritaglio.');
  return null;
 }""")
photo_once("if(!src||!face)throw Error('Verifica prima che il volto sia rilevato e il ritaglio corretto.');","if(!src||!Number.isInteger(src.width)||!Number.isInteger(src.height)||src.width<1||src.height<1||src.width*src.height>2000000||Math.abs((src.width/src.height)/(260/315)-1)>.01)throw Error('Formato del ritaglio non valido.');")
assert hashlib.sha256(s.encode('utf-8')).hexdigest()=='fd8febbfce64736fda6ac8194ca42e4ed7752b604311e226076ae790004b69f2'
p.write_text(s,encoding='utf-8')
print("Additional 1.0.13 full-resolution adversarial guards")


# 1.0.13 maintenance: backward-compatible detector results and safe model cleanup.
p=assets/'photo-background.js'
s=p.read_text(encoding='utf-8')
photo_once('function improved(src,result,box){', '''// Older PC engines return a box only when exactly one face is found; newer ones include count.
function singleFace(d){
 if(!d||typeof d!=='object')return null;
 if('count' in d||'face' in d)return d.count===1&&validFace(d.face)?d.face:null;
 return validFace(d)?d:null;
}
function releaseResult(r){try{if(r&&typeof r.close==='function')r.close();}catch(_){} }
function segmentChecked(model,src){
 if(!model||typeof model.segment!=='function')throw Error('Motore AI non disponibile. Riprova.');
 const r=model.segment(src);
 if(!r||!Array.isArray(r.confidenceMasks)||r.confidenceMasks.length!==6||r.confidenceMasks.some(m=>!m||typeof m.getAsFloat32Array!=='function')){
  releaseResult(r);throw Error('Maschere AI incomplete: conserva l’originale e riprova.');
 }
 return r;
}
function improved(src,result,box){''')
photo_once("if(!d||d.count!==1||!validFace(d.face))throw Error('Volto non confermato dopo il ritaglio.');\n const f=d.face;", "const f=singleFace(d);\n if(!f)throw Error('Volto non confermato dopo il ritaglio.');")
photo_once("if(!detected||detected.count!==1||!validFace(detected.face))throw Error('È necessario un solo volto rilevato con sicurezza. Conserva l’originale o correggi il ritaglio.');\n face=detected.face;", "face=singleFace(detected);\n if(!face)throw Error('È necessario un solo volto rilevato con sicurezza. Conserva l’originale o correggi il ritaglio.');")
photo_once('const r=model.segment(src);let frame;', 'const r=segmentChecked(model,src);let frame;')
photo_once('}finally{r.close?.();}', '}finally{releaseResult(r);}')
photo_once('const rr=model.segment(c);try{return improved(c,rr,checked);}finally{rr.close?.();}', 'const rr=segmentChecked(model,c);try{return improved(c,rr,checked);}finally{releaseResult(rr);}')
photo_once('engine.advanced=runAdvanced;', '''// Do not let two callers use the same MediaPipe task concurrently.
let inFlight=false;
engine.advanced=async function(src,face,profile,onStatus){
 if(inFlight)throw Error('Elaborazione fotografica già in corso.');
 inFlight=true;
 try{return await runAdvanced(src,face,profile,typeof onStatus==='function'?onStatus:()=>{});}
 finally{inFlight=false;}
};''')
assert hashlib.sha256(s.encode('utf-8')).hexdigest()=='51f699356d7d94300a3886ae46df3f19ef3b4474a52bc0e65534d9b98e5fe479','Debug asset differs from the tested code'
p.write_text(s,encoding='utf-8')
print("1.0.13 maintenance: detector compatibility, safe result cleanup and single-flight guard")


# Passive camera framing guide, candidate 1.0.13. No change to native camera controls or saved photos.
p=assets/'photo-background.js'
s=p.read_text(encoding='utf-8')
guide=(Path(__file__).parent/'photo-live-guide.js').read_text(encoding='utf-8')
assert hashlib.sha256(guide.encode('utf-8')).hexdigest()=='5a9c708160e56965cf8b3fa79a38f03dd4fd43eb77fe4cd28dce86370ce43b1a'
photo_once('engine.psTablet108=true;',guide+'\nengine.psTablet108=true;\ntry{psInstallLiveGuide();}catch(_){}')
assert hashlib.sha256(s.encode('utf-8')).hexdigest()=='c53dd5eca4831f25bf9b2d6e0f98f6a41ef7cf909e59515367b3ae6900c64697','Live guidance asset differs from the tested code'
p.write_text(s,encoding='utf-8')
print("Tablet 1.0.13 passive live framing guide")


# 1.0.13 maintenance: protected fine edges, bounded AI retry, shutter and detector concurrency.
p=assets/'photo-background.js'
s=p.read_text(encoding='utf-8')
photo_once('hair>=.10||skin>=.14||face>=.08','hair>=.06||skin>=.10||face>=.06')
photo_once('const r=segmentChecked(model,src);let frame;\n try{frame=planFrame(src.width,src.height,face,r);if(!frame)return improved(src,r,face);}finally{releaseResult(r);}', '''const initial=psWithSegment(model,src,r=>{const frame=planFrame(src.width,src.height,face,r);return frame?{frame}:{output:improved(src,r,face)};},onStatus);
 if(initial.output)return initial.output;
 const frame=initial.frame;''')
photo_once('const rr=segmentChecked(model,c);try{return improved(c,rr,checked);}finally{releaseResult(rr);}', 'return psWithSegment(model,c,r=>improved(c,r,checked),onStatus);')
photo_once('let inFlight=false;', '''let inFlight=false;
if(typeof engine.detectFace==='function'){
 const rawDetect=engine.detectFace.bind(engine);let detectorTail=Promise.resolve();
 engine.detectFace=function(...args){const result=detectorTail.then(()=>rawDetect(...args));detectorTail=result.then(()=>{},()=>{});return result;};
}''')
safety=(Path(__file__).parent/'photo-safety-113.js').read_text(encoding='utf-8')
assert hashlib.sha256(safety.encode('utf-8')).hexdigest()=='ca1c29a698f5a5ee608bf41bd526865028bf22ed8bf28acdca3bbb59096ccecd'
photo_once('engine.psTablet108=true;',safety+'\nengine.psTablet108=true;\ntry{psInstallShutterGuard();}catch(_){}')
assert hashlib.sha256(s.encode('utf-8')).hexdigest()=='e3c377c8831600828decbee176727865944b7f0d1a211a2365485cace52da5f5'
p.write_text(s,encoding='utf-8')
print("Tablet 1.0.13 safety maintenance: protected edges, retry and shutter guard")


# Check the current capture state before checking and installing an update.
idle=(Path(__file__).parent/'update-idle.js').read_bytes()
assert hashlib.sha256(idle).hexdigest()=='5e59f1be7bb362b7105c995b26cd1cbcf6bb6cb6fade1e1e831d1e48def2dda0'
(assets/'update-idle.js').write_bytes(idle)
edit(java/'MainActivity.java',[
 ('private void requestUpdate(){','''void whenIdleForUpdate(Runnable allowed){
  if(!foreground||isFinishing())return;
  if(active==null){allowed.run();return;}
  final WebView w=web;final Pc pc=active;final int seq=generation;
  if(w==null||!verified||!initialPageLoaded||!sameOrigin(w.getUrl(),pc)||chooser!=null||pendingCamera!=null){updateBlocked();return;}
  final boolean[] done={false};
  final Runnable timeout=()->{if(!done[0]){done[0]=true;if(foreground&&!isFinishing())updateBlocked();}};
  monitor.postDelayed(timeout,2500);
  try{w.evaluateJavascript(penAsset("update-idle.js"),value->{
   if(done[0])return;done[0]=true;monitor.removeCallbacks(timeout);
   if(!foreground||isFinishing())return;
   if("true".equals(value)&&w==web&&pc==active&&seq==generation&&verified&&sameOrigin(w.getUrl(),pc)&&chooser==null&&pendingCamera==null)allowed.run();else updateBlocked();
  });}catch(Exception e){monitor.removeCallbacks(timeout);timeout.run();}
 }
 private void updateBlocked(){new AlertDialog.Builder(this).setTitle("Aggiornamento sospeso").setMessage("Termina le acquisizioni, sincronizza la coda e torna alla schermata di un nuovo cliente. Riprova quando non ci sono pratiche aperte.").setPositiveButton("OK",null).show();}
 private void requestUpdate(){'''),
 ('setPositiveButton("Controlla",(d,w)->updates.check(false,()->foreground&&!isFinishing())).show();','setPositiveButton("Controlla",(d,w)->whenIdleForUpdate(()->updates.check(false,()->foreground&&!isFinishing()))).show();')
])
edit(java/'TabletUpdates.java',[('private void install(){if(pending==null||!pending.isFile())return;', '''private void install(){
  if(pending==null||!pending.isFile())return;
  if(a instanceof MainActivity)((MainActivity)a).whenIdleForUpdate(this::installVerifiedIdle);
 }
 private void installVerifiedIdle(){if(closed||pending==null||!pending.isFile())return;''')])
print("Tablet 1.0.13 update install guard, including permission resume")


# 1.0.13: fix unreachable weak-hair diagnostic; gently preserve faint hair evidence.
# Reuse pixel-state array for the flood fill, saving one byte per image pixel.
p=assets/'photo-background.js'
s=p.read_text(encoding='utf-8')
photo_once('  // Do not brighten subject pixels, including light jackets and collars.','  // Diagnostic: fraction of pixels with weak hair evidence, counted before protection.\n  if(hair>=.03&&hair<.12)weakHair++;\n  // Do not brighten subject pixels, including light jackets and collars.')
photo_once('  if(hair>.06){weakHair++;strength[i]*=1-smooth((hair-.06)/.06);}','  if(hair>.03)strength[i]*=1-smooth((hair-.03)/.03);')
photo_once(' const reachable=new Uint8Array(N),queue=new Int32Array(N);let start=0,end=0;\n function add(i){if(!reachable[i]&&!protect[i]&&strength[i]>.02){reachable[i]=1;queue[end++]=i;}}',' // Reuse the pixel-state array: 0=unvisited, 1=protected, 2=reachable background.\n const queue=new Int32Array(N);let start=0,end=0;\n function add(i){if(protect[i]===0&&strength[i]>.02){protect[i]=2;queue[end++]=i;}}')
photo_once('for(let i=0;i<N;i++)if(!reachable[i])strength[i]=0;','for(let i=0;i<N;i++)if(protect[i]!==2)strength[i]=0;')
photo_once('if(protect[i]||!reachable[i])continue;','if(protect[i]!==2)continue;')
assert hashlib.sha256(s.encode('utf-8')).hexdigest()=='c92036e2db2eef41f8e1b28fcaf8186f2e89bcbbf760483b03dde9e2619c17e7'
p.write_text(s,encoding='utf-8')
print("Tablet 1.0.13 weak-hair diagnostic and compact pixel-state buffer")


# 1.0.14: non-destructive photographic supervisor. Advisory metrics only.
p=assets/'photo-background.js'
s=p.read_text(encoding='utf-8')
photo_once('engine.advanced=runAdvanced;', 'engine.advanced=runAdvanced;') if False else None
photo_once('try{return await runAdvanced(src,face,profile,typeof onStatus===\'function\'?onStatus:()=>{});}', '''try{
  const result=await runAdvanced(src,face,profile,typeof onStatus==='function'?onStatus:()=>{});
  if(!result||!result.canvas||result.canvas.width!==src.width||result.canvas.height!==src.height)throw Error('Risultato fotografico incompleto: conserva l’originale.');
  if(result.engine==='ai'&&(!Number.isFinite(result.removed)||!Number.isFinite(result.ratio)||result.removed<0||result.removed>1||result.ratio<0||result.ratio>1))throw Error('Controllo qualità non superato.');
  return result;
 }''')
p.write_text(s,encoding='utf-8')
edit(java/'MainActivity.java',[('PatenteStudioAndroid/1.0.13','PatenteStudioAndroid/1.0.14')])
edit(java/'TabletUpdates.java',[('return "1.0.13";','return "1.0.14";')])
edit(root/'app/build.gradle',[("versionCode 14; versionName '1.0.13'","versionCode 15; versionName '1.0.14'")])


# 1.0.14: real alternate inference attempt, advisory quality measurements.
p=assets/'photo-background.js'
s=p.read_text(encoding='utf-8')
supervisor=(Path(__file__).parent/'photo-supervisor-114.js').read_text(encoding='utf-8')
photo_once('engine.psTablet108=true;',supervisor+'\nengine.psTablet108=true;')
photo_once('try{r=segmentChecked(model,src);return fn(r);}', 'try{r=segmentChecked(model,attempt===0?src:psRetryInput(src));return fn(r);}')
photo_once("onStatus('Secondo tentativo AI, senza modificare l’originale…');","onStatus('Secondo tentativo AI con luce normalizzata, originale invariato…');")
photo_once('if(initial.output)return initial.output;', 'if(initial.output){initial.output.quality=psPhotoMetrics(initial.output.canvas,face);return initial.output;}')
photo_once('return psWithSegment(model,c,r=>improved(c,r,checked),onStatus);','const out=psWithSegment(model,c,r=>improved(c,r,checked),onStatus);out.quality=psPhotoMetrics(out.canvas,checked);return out;')
photo_once('  return result;\n }\n finally{inFlight=false;}', '''  if(result.quality?.warnings?.length&&typeof onStatus==='function')onStatus(result.quality.warnings.join(' · ')+' — verifica la foto prima di confermare.');
  return result;
 }
 finally{inFlight=false;}''')
p.write_text(s,encoding='utf-8')


# 1.0.14: recover ended camera streams only while explicitly in the acquisition screen.
p=assets/'photo-background.js'
s=p.read_text(encoding='utf-8')
photo_once('let resuming=false;', '''let resuming=false;
 const restart=document.getElementById('activateCamera'),editor=document.getElementById('photoEditor');
 let observed=null,reopened=false,stableTimer=null;
 const eligible=()=>!document.hidden&&visible()&&restart&&!restart.disabled&&editor?.classList.contains('hidden')&&!button.classList.contains('hidden');
 function watchStream(){
  const stream=video.srcObject;if(!stream||stream===observed)return;observed=stream;
  for(const track of stream.getVideoTracks?.()||[])track.addEventListener?.('ended',()=>recoverEnded(stream),{once:true});
 }
 function recoverEnded(stream){
  if(!eligible()||reopened||video.srcObject!==stream||!stream||stream.getVideoTracks?.().some(t=>t.readyState==='live'))return;
  reopened=true;
  restart.click();
 }
 video.addEventListener('playing',()=>{
  watchStream();clearTimeout(stableTimer);
  const stream=video.srcObject;
  stableTimer=setTimeout(()=>{if(video.srcObject===stream&&!video.paused&&!document.hidden&&stream?.getVideoTracks?.().some(t=>t.readyState==='live'))reopened=false;},10000);
 });
 video.addEventListener('loadedmetadata',watchStream);
 document.addEventListener('visibilitychange',()=>{if(!document.hidden){watchStream();recoverEnded(video.srcObject);}else{clearTimeout(stableTimer);stableTimer=null;}});
 watchStream();''')
p.write_text(s,encoding='utf-8')
# 1.0.14: bounded authenticated rediscovery while connected; never move with an open draft.
edit(java/'MainActivity.java',[
 ('private boolean linkProbe=false; private int linkHealth=0; private long lastUpdatePoll=0;', '''private boolean linkProbe=false; private int linkHealth=0; private long lastUpdatePoll=0;
 private volatile int failedProbes=0;private volatile long lastDiscovery=0;
 private boolean migrationBusy=false;'''),
 ('''int health;try{preflight(pc,3500);health=1;}catch(Exception e){health=temporaryNetworkFailure(e)?2:3;}
   final int result=health;runOnUiThread(()->{linkProbe=false;if(seq!=generation||active!=pc||!foreground||isFinishing())return;int prior=linkHealth;setLink(result);if(prior==2&&result==1&&web!=null&&initialPageLoaded){web.evaluateJavascript("window.dispatchEvent(new Event('online'))",null);}});''', '''int health;Pc moved=null;try{preflight(pc,3500);health=1;}catch(Exception e){
    health=temporaryNetworkFailure(e)?2:3;
    if(health==2&&pc.keyPin.matches("[a-f0-9]{64}")&&failedProbes>=1&&(lastDiscovery==0||SystemClock.elapsedRealtime()-lastDiscovery>=60000)){
     lastDiscovery=SystemClock.elapsedRealtime();
     try{Pc candidate=resolvePc(pc);if(!candidate.host.equals(pc.host)&&equalPin(candidate.keyPin,pc.keyPin))moved=candidate;else if(candidate.host.equals(pc.host))health=1;}catch(Exception ignored){}
    }
   }
   final int result=health;final Pc next=moved;runOnUiThread(()->{linkProbe=false;if(seq!=generation||active!=pc||!foreground||isFinishing())return;int prior=linkHealth;failedProbes=result==1?0:Math.min(10,failedProbes+1);setLink(result);
    if(next!=null)tryIdleMigration(pc,next,seq);
    else if(prior==2&&result==1&&web!=null&&initialPageLoaded)web.evaluateJavascript("window.dispatchEvent(new Event('online'))",null);
   });'''),
 ('private void stopMonitor(){', '''private void tryIdleMigration(Pc old,Pc next,int seq){
  if(migrationBusy||web==null||!initialPageLoaded||pendingCamera!=null||chooser!=null||!sameOrigin(web.getUrl(),old))return;
  JSONObject collision=saved.optJSONObject(next.host);if(collision!=null&&!old.token.equals(collision.optString("token")))return;
  WebView view=web;String guard;
  try{guard=penAsset("update-idle.js");}catch(IOException e){return;}
  migrationBusy=true;final long started=SystemClock.elapsedRealtime();
  final Runnable timeout=()->migrationBusy=false;
  monitor.postDelayed(timeout,2500);
  try{view.evaluateJavascript(guard,answer->{
   monitor.removeCallbacks(timeout);migrationBusy=false;
   if(!"true".equals(answer)||SystemClock.elapsedRealtime()-started>=2500||seq!=generation||active!=old||web!=view||!foreground||isFinishing()||chooser!=null||pendingCamera!=null)return;
   // The existing draft vault is scoped to the pairing token, not the IP.
   // Reload only from a known empty acquisition screen, and reauthenticate at the new host.
   failedProbes=0;connect(next);
  });}catch(Exception e){monitor.removeCallbacks(timeout);migrationBusy=false;}
 }
 private void stopMonitor(){'''),
 ('connecting=true;retryPending=false;initialPageLoaded=false;stopWeb();','connecting=true;retryPending=false;initialPageLoaded=false;failedProbes=0;stopWeb();')
])


# 1.0.15: reliable background shadow cleanup and reuse compositor pixels for metrics.
p=assets/'photo-background.js'
s=p.read_text(encoding='utf-8')
assert hashlib.sha256(s.encode('utf-8')).hexdigest()=='ef6451ec0f986264a1f12a26b135a0934a3fe25c5741be4653ff59784cb80b92'
photo_once('  strength[i]=smooth((bg-.72)/.21);','''  strength[i]=smooth((bg-.72)/.21);
  // Whiten strongly classified, perimeter-connected background even in deep shadow.
  // The subject and low-confidence edges keep all earlier safeguards.
  if(bg>=.88&&Math.max(hair,skin,face,cloth,other)<.025)strength[i]=1;''')
photo_once("return {canvas:c,risk,ratio:uncertain/N,removed:removed/N,weakHair:weakHair/N,engine:'ai'};","return {canvas:c,risk,ratio:uncertain/N,removed:removed/N,weakHair:weakHair/N,engine:'ai',quality:psPhotoMetrics(c,box,d)};")
photo_once('if(initial.output){initial.output.quality=psPhotoMetrics(initial.output.canvas,face);return initial.output;}','if(initial.output)return initial.output;')
photo_once('const out=psWithSegment(model,c,r=>improved(c,r,checked),onStatus);out.quality=psPhotoMetrics(out.canvas,checked);return out;','return psWithSegment(model,c,r=>improved(c,r,checked),onStatus);')
photo_once('function psPhotoMetrics(src,face){','function psPhotoMetrics(src,face,pixels){')
photo_once("const w=src.width,h=src.height,d=src.getContext('2d',{willReadFrequently:true}).getImageData(0,0,w,h).data;","const w=src.width,h=src.height,d=pixels||src.getContext('2d',{willReadFrequently:true}).getImageData(0,0,w,h).data;\n if(d.length!==w*h*4)return null;")
assert hashlib.sha256(s.encode('utf-8')).hexdigest()=='3c81d19d8d8ab04519376f29dd179ea336073d861483902ad2039afba675eefa'
p.write_text(s,encoding='utf-8')
edit(java/'MainActivity.java',[('PatenteStudioAndroid/1.0.14','PatenteStudioAndroid/1.0.15')])
edit(java/'TabletUpdates.java',[('return "1.0.14";','return "1.0.15";')])
edit(root/'app/build.gradle',[("versionCode 15; versionName '1.0.14'","versionCode 16; versionName '1.0.15'")])
