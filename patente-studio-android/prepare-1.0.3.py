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


# Tablet 1.0.10 candidate: authenticated live IP rediscovery, conservative capture guard,
# local AI timings, no Windows or signature changes.
p=java/'MainActivity.java'
s=p.read_text(encoding='utf-8')
def once110(old,new):
 global s
 assert s.count(old)==1,old
 s=s.replace(old,new,1)
once110('private boolean linkProbe=false; private int linkHealth=0; private long lastUpdatePoll=0;', '''private boolean linkProbe=false; private int linkHealth=0; private long lastUpdatePoll=0;
 private int failedProbes=0;private long lastDiscovery=0;
 private int aiRuns=0,aiOk=0;private long aiLast=0,aiCold=0,aiWarmSum=0;private int aiWarmCount=0;private String aiOutcome="Non misurata";
 private boolean idleGuardBusy=false;''')
once110('linkHealth==3?"● Verifica QR":"● Verifica"','linkHealth==3?"● Verifica QR":linkHealth==4?"● IP cambiato":"● Verifica"')
once110('linkHealth==3?0xffffd18a:Color.WHITE','(linkHealth==3||linkHealth==4)?0xffffd18a:Color.WHITE')
a=s.index('   int health;try{preflight(pc,3500);health=1;}')
b=s.index('\n  });}',a)
s=s[:a]+'''   int health;Pc moved=null;try{preflight(pc,3500);health=1;}catch(Exception e){
    health=temporaryNetworkFailure(e)?2:3;
    // Discovery is bounded and authenticates the existing TLS public key and role.
    if(pc.keyPin.matches("[a-f0-9]{64}")&&failedProbes>=1&&SystemClock.elapsedRealtime()-lastDiscovery>=60000){
     lastDiscovery=SystemClock.elapsedRealtime();
     try{Pc candidate=resolvePc(pc);if(!candidate.host.equals(pc.host)&&equalPin(candidate.keyPin,pc.keyPin))moved=candidate;else if(candidate.host.equals(pc.host))health=1;}catch(Exception ignored){}
    }
   }
   final int result=health;final Pc next=moved;runOnUiThread(()->{
    linkProbe=false;if(seq!=generation||active!=pc||!foreground||isFinishing())return;
    int prior=linkHealth;failedProbes=result==1?0:Math.min(10,failedProbes+1);
    setLink(next!=null?4:result);
    if(next!=null){tryIdleMigration(pc,next,seq);}
    else if((prior==2||prior==4)&&result==1&&web!=null&&initialPageLoaded){web.evaluateJavascript("window.dispatchEvent(new Event('online'))",null);}
   });'''+s[b:]
once110('private void stopMonitor(){monitor.removeCallbacks(refreshTask);refreshId++;}', '''private void tryIdleMigration(Pc old,Pc next,int seq){
  if(idleGuardBusy||web==null||!initialPageLoaded||pendingCamera!=null||chooser!=null)return;
  JSONObject collision=saved.optJSONObject(next.host);if(collision!=null&&!old.token.equals(collision.optString("token")))return;
  WebView view=web;idleGuardBusy=true;
  view.evaluateJavascript("typeof window.psTabletIdle110==='function'&&window.psTabletIdle110(true)",answer->{
   idleGuardBusy=false;
   if(!"true".equals(answer)||seq!=generation||active!=old||web!=view||!foreground||isFinishing()||chooser!=null||pendingCamera!=null)return;
   // Same pairing and public key: only switch from an explicitly empty capture screen.
   generation++;stopWeb();active=next;connecting=false;retryPending=false;initialPageLoaded=false;failedProbes=0;
   try{saveVerifiedPc(next);rememberPc(next);}catch(Exception ignored){}
   verified=true;setLink(1);shell();openWeb(next);
   Toast.makeText(this,"PC ritrovato al nuovo indirizzo. Collegamento ripristinato.",Toast.LENGTH_LONG).show();
  });
 }
 private void ifCaptureIdle(Runnable action){
  if(active==null||(web==null&&!connecting)){action.run();return;}
  if(web==null||!initialPageLoaded||pendingCamera!=null||chooser!=null){
   Toast.makeText(this,"Attendi il completamento della connessione o dell’acquisizione.",Toast.LENGTH_LONG).show();return;
  }
  WebView view=web;int seq=generation;
  view.evaluateJavascript("typeof window.psTabletIdle110==='function'&&window.psTabletIdle110(false)",answer->{
   if(seq!=generation||web!=view||!foreground||isFinishing())return;
   if("true".equals(answer))action.run();else new AlertDialog.Builder(this).setTitle("Pratica da proteggere").setMessage("Termina la pratica e attendi che la coda sia vuota. Poi torna alla schermata del nuovo cliente. Non verranno ricaricate foto o firme in corso.").setPositiveButton("OK",null).show();
  });
 }
 private void stopMonitor(){monitor.removeCallbacks(refreshTask);refreshId++;}''')
once110('private int failedProbes=0;private long lastDiscovery=0;', 'private volatile int failedProbes=0;private volatile long lastDiscovery=0;')
once110('SystemClock.elapsedRealtime()-lastDiscovery>=60000','(lastDiscovery==0||SystemClock.elapsedRealtime()-lastDiscovery>=60000)')
once110('retryPending=false;initialPageLoaded=false;stopWeb();verified=false;active=pc;setLink(0);','retryPending=false;initialPageLoaded=false;failedProbes=0;lastDiscovery=0;stopWeb();verified=false;active=pc;setLink(0);')
once110('private void requestUpdate(){','private void requestUpdate(){ifCaptureIdle(this::requestUpdateIdle);}\n private void requestUpdateIdle(){')
once110('.setPositiveButton("Gestisci",(d,w)->showHome()).show();}', '.setPositiveButton("Gestisci",(d,w)->ifCaptureIdle(this::showHome)).show();}')
once110('.setPositiveButton("Ricarica",(a,b)->connect(pc)).show();','.setPositiveButton("Ricarica",(a,b)->ifCaptureIdle(()->connect(pc))).show();')
once110('new WebView(this);bindDraftVault(web,pc);installPenStart(web,pc);','new WebView(this);bindDraftVault(web,pc);bindAiMetrics(web,pc);installPenStart(web,pc);')
once110('private void installPenStart(WebView view,Pc pc){','''private void bindAiMetrics(WebView view,Pc pc){
  if(!androidx.webkit.WebViewFeature.isFeatureSupported(androidx.webkit.WebViewFeature.WEB_MESSAGE_LISTENER))return;
  androidx.webkit.WebViewCompat.addWebMessageListener(view,"PatenteAiMetrics",Collections.singleton(pc.origin()),(sender,message,origin,mainFrame,reply)->{
   if(!mainFrame||sender!=web||active!=pc||!verified||!sameOrigin(origin.toString(),pc)||isFinishing())return;
   String raw=message.getData();if(raw==null||raw.length()>180)return;
   try{JSONObject j=new JSONObject(raw);long ms=j.getLong("ms");String outcome=j.getString("outcome");
    if(ms<0||ms>600000||!Arrays.asList("ai","fallback","error").contains(outcome))return;
    aiLast=ms;aiRuns++;aiOutcome=outcome;
    if("ai".equals(outcome)){aiOk++;if(aiOk==1)aiCold=ms;else{aiWarmSum+=ms;aiWarmCount++;}}
   }catch(Exception ignored){}
  });
 }
 private String aiReport(){return aiRuns==0?"AI: nessuna misurazione in questa sessione.":"AI: "+aiRuns+" elaborazioni; ultimo tentativo "+aiLast+" ms ("+aiOutcome+")."+(aiOk>0?"\\nPrima elaborazione AI: "+aiCold+" ms.":"")+(aiWarmCount>0?"\\nMedia AI successive: "+(aiWarmSum/aiWarmCount)+" ms ("+aiWarmCount+" prove).":"");}
 private void installPenStart(WebView view,Pc pc){''')
once110('+" MB\\nI controlli non registrano dati dei clienti."','+" MB\\n"+aiReport()+"\\nI controlli non registrano dati dei clienti."')
once110('w.evaluateJavascript(penAsset("signature.js"),null);','w.evaluateJavascript(penAsset("signature.js"),null);\n   w.evaluateJavascript(penAsset("recovery-guard.js"),null);')
once110('PatenteStudioAndroid/1.0.9','PatenteStudioAndroid/1.0.10')
p.write_text(s,encoding='utf-8')
# Report only numeric duration and enumerated outcome, never image or patient information.
p=assets/'photo-background.js'
s=p.read_text(encoding='utf-8')
a=s.index('engine.advanced=async function(')
s=s[:a]+s[a:].replace('engine.advanced=async function(','const runAdvanced=async function(',1)
a=s.index('engine.psTablet108=true;')
s=s[:a]+'''engine.advanced=async function(...args){
 const start=performance.now();let outcome='error';
 try{const r=await runAdvanced(...args);outcome=r&&r.engine==='ai'?'ai':'fallback';return r;}
 finally{try{window.PatenteAiMetrics?.postMessage(JSON.stringify({ms:Math.round(performance.now()-start),outcome}));}catch(_){}}
};
'''+s[a:]
p.write_text(s,encoding='utf-8')
edit(java/'TabletUpdates.java',[('return "1.0.9";','return "1.0.10";')])
edit(root/'app/build.gradle',[("versionCode 10; versionName '1.0.9'","versionCode 11; versionName '1.0.10'")])

(assets/'recovery-guard.js').write_text("(()=>{\n'use strict';\nif(window.top!==window)return;\nwindow.psTabletIdle110=function(lock){\n const by=id=>document.getElementById(id);\n const hidden=e=>!!e&&e.classList.contains('hidden');\n const c=by('captureScreen'),p0=c&&c.querySelector('.capture-step[data-page=\"0\"]');\n const surname=by('surname'),first=by('firstName'),claim=by('psClaimCode'),claimButton=by('psClaimButton'),q=by('queuedCount'),qBanner=by('queuedBanner'),rec=by('captureRecovery'),recStatus=by('captureRecoveryStatus'),editor=by('photoEditor'),camera=by('cameraVideo'),send=by('sendJob');\n if(!c||hidden(c)||!p0||hidden(p0)||!surname||!first||!q||!qBanner||!rec||!recStatus||!editor||!camera||!send)return false;\n if(surname.value.trim()||first.value.trim()||(claim&&claim.value.trim())||(claimButton&&claimButton.disabled))return false;\n if(q.textContent.trim()!=='0'||!hidden(qBanner)||!hidden(editor)||camera.srcObject||by('icaoConfirm')?.checked)return false;\n const s=recStatus.textContent.trim();\n if(rec.checked?!s.startsWith('Recupero cifrato attivo'):!s.startsWith('Disattivato:'))return false;\n if(lock){document.body.inert=true;setTimeout(()=>{if(document.body)document.body.inert=false;},3000);}\n return true;\n};\n})();",encoding='utf-8')
print("Tablet 1.0.10 conservative IP recovery and AI timings candidate prepared")


# Harden the idle guard against an outstanding send and delayed JS callback.
p=assets/'recovery-guard.js'
s=p.read_text(encoding='utf-8')
assert "||camera.srcObject||" in s
s=s.replace("||camera.srcObject||","||camera.srcObject||send.disabled||")
s=s.replace("if(lock){document.body.inert=true;","if(lock){if(!document.body||!('inert' in document.body)||document.body.inert)return false;document.body.inert=true;")
p.write_text(s,encoding='utf-8')
edit(java/'MainActivity.java',[
 ('WebView view=web;idleGuardBusy=true;','WebView view=web;idleGuardBusy=true;final long guardStarted=SystemClock.elapsedRealtime();'),
 ('if(!"true".equals(answer)||seq!=generation','if(!"true".equals(answer)||SystemClock.elapsedRealtime()-guardStarted>=2500||seq!=generation')
])


# Tablet-only encrypted capture outbox, experimental; production feed remains unchanged.
(java/'CaptureOutbox.java').write_text("package it.jorrob.patentetab;\n\nimport android.content.Context;\nimport org.json.*;\nimport java.io.IOException;\nimport java.util.Objects;\n\n/** Separate, encrypted, atomic outbox; no address, no expiry of unsent records. */\nfinal class CaptureOutbox {\n private static final int MAX=8;\n private final DraftVault vault;\n CaptureOutbox(Context context,String token,String trust)throws Exception{\n  if(!trust.matches(\"[a-f0-9]{64}\")||!token.matches(\"[A-Za-z0-9_-]{20,128}\"))throw new IOException(\"Associazione non valida\");\n  vault=new DraftVault(context,\"capture-outbox-v1:\"+trust+\":\"+token);\n }\n private static String id(JSONObject p)throws Exception{\n  String x=p.getString(\"client_request_id\");\n  if(!x.matches(\"[a-fA-F0-9-]{32,40}\"))throw new IOException(\"Identificativo non valido\");\n  return x;\n }\n private static JSONObject payload(JSONObject p)throws Exception{\n  JSONObject x=new JSONObject().put(\"client_request_id\",id(p));\n  for(String key:new String[]{\"name\",\"surname\"}){\n   String n=p.getString(key);if(n.isEmpty()||n.length()>160)throw new IOException(\"Nome non valido\");x.put(key,n);\n  }\n  for(String key:new String[]{\"photo\",\"signature\"}){\n   String data=p.getString(key);if(!data.startsWith(\"data:image/jpeg;base64,\")||data.length()<32||data.length()>1400000)throw new IOException(\"JPEG non valido\");\n   x.put(key,data);\n  }\n  if(!p.getBoolean(\"icao_confirmed\"))throw new IOException(\"Conferma visiva mancante\");\n  return x.put(\"icao_confirmed\",true);\n }\n private static boolean sameContent(JSONObject a,JSONObject b){\n  for(String k:new String[]{\"name\",\"surname\",\"photo\",\"signature\"})if(!Objects.equals(a.optString(k),b.optString(k)))return false;\n  return true;\n }\n private static JSONArray items(JSONObject s)throws Exception{return s.getJSONArray(\"pending\");}\n private static JSONObject find(JSONArray a,String id)throws Exception{\n  for(int i=0;i<a.length();i++){JSONObject x=a.getJSONObject(i);if(id.equals(id(x.getJSONObject(\"payload\"))))return x;}return null;\n }\n private static JSONArray list(JSONObject s)throws Exception{\n  JSONArray a=items(s),out=new JSONArray();\n  for(int i=0;i<a.length();i++)out.put(a.getJSONObject(i).getJSONObject(\"payload\"));\n  return out;\n }\n private static boolean receiptMatches(JSONObject p,JSONObject receipt)throws Exception{\n  String photo=receipt.optString(\"photo_filename\"),sig=receipt.optString(\"signature_filename\");\n  return id(p).equals(receipt.optString(\"client_request_id\"))&&\n   p.getString(\"name\").equals(receipt.optString(\"name\"))&&p.getString(\"surname\").equals(receipt.optString(\"surname\"))&&\n   receipt.optString(\"id\").matches(\"[a-fA-F0-9]{16}\")&&\n   photo.startsWith(\"FOTO \")&&sig.startsWith(\"FIRMA \")&&photo.endsWith(\".jpg\")&&sig.endsWith(\".jpg\")&&\n   !photo.contains(\"/\")&&!photo.contains(\"\\\\\")&&!sig.contains(\"/\")&&!sig.contains(\"\\\\\")&&\n   photo.substring(5).equals(sig.substring(6))&&\n   receipt.optInt(\"photo_bytes\",0)>0&&receipt.optInt(\"photo_bytes\",0)<=35000&&\n   receipt.optInt(\"signature_bytes\",0)>0&&receipt.optInt(\"signature_bytes\",0)<=20000;\n }\n synchronized JSONObject handle(JSONObject req)throws Exception{\n  JSONObject s=vault.read();JSONArray a=items(s);String op=req.getString(\"op\");\n  if(\"stage\".equals(op)){\n   JSONObject p=payload(req.getJSONObject(\"payload\"));String id=id(p);JSONObject old=find(a,id);\n   if(old!=null){\n    if(!sameContent(p,old.getJSONObject(\"payload\")))throw new IOException(\"Identificativo già associato a dati diversi\");\n    if(old.optBoolean(\"blocked\")&&!req.optBoolean(\"import\"))throw new IOException(\"Invio sospeso: verifica la pratica sul PC\");\n   }else{\n    for(int i=0;i<a.length();i++)if(sameContent(p,a.getJSONObject(i).getJSONObject(\"payload\")))throw new IOException(\"Acquisizione identica già in coda\");\n    if(a.length()>=MAX)throw new IOException(\"Coda piena\");\n    a.put(new JSONObject().put(\"payload\",p).put(\"blocked\",false));vault.write(s);\n   }\n  }else if(\"confirm\".equals(op)){\n   String id=req.getString(\"requestId\");JSONObject item=find(a,id);\n   if(item==null)throw new IOException(\"Acquisizione non presente\");\n   if(!receiptMatches(item.getJSONObject(\"payload\"),req.getJSONObject(\"receipt\")))throw new IOException(\"Ricevuta non coerente: acquisizione conservata\");\n   JSONArray rest=new JSONArray();for(int i=0;i<a.length();i++)if(!id.equals(id(a.getJSONObject(i).getJSONObject(\"payload\"))))rest.put(a.getJSONObject(i));\n   s.put(\"pending\",rest);vault.write(s);\n  }else if(\"block\".equals(op)){\n   JSONObject item=find(a,req.getString(\"requestId\"));if(item!=null){item.put(\"blocked\",true);vault.write(s);}\n  }else if(\"ack\".equals(op)){\n   if(find(a,req.getString(\"requestId\"))!=null)throw new IOException(\"Ricevuta non verificata: acquisizione conservata\");\n  }else if(\"discard\".equals(op)){\n   if(a.length()>0)throw new IOException(\"Acquisizioni in attesa: cancellazione non consentita\");\n  }else if(!\"load\".equals(op))throw new IOException(\"Operazione non valida\");\n  return new JSONObject().put(\"pending\",list(s));\n }\n}\n",encoding='utf-8')
(assets/'capture-outbox.js').write_text("(()=>{\n'use strict';\nif(window.top!==window||!window.PatenteOutbox||window.psNativeOutboxInstalled)return;\nwindow.psNativeOutboxInstalled=true;\nwindow.psNativeQueueReady=false;window.psNativePendingCount=-1;window.psNativeOutboxBusy=0;\nconst bridge=window.PatenteOutbox,rawFetch=window.fetch.bind(window),calls=new Map();\nlet seq=0,original,imported=false,serial=Promise.resolve();\nconst consentKey='ps-capture-recovery-consent-v1';\nlet hadConsent=true;try{hadConsent=localStorage.getItem(consentKey)==='yes';localStorage.setItem(consentKey,'yes');}catch(_){}\nbridge.onmessage=e=>{try{const r=JSON.parse(e.data),p=calls.get(r.id);if(!p)return;calls.delete(r.id);clearTimeout(p.timer);if(!r.ok){window.psNativeQueueReady=false;p.reject(Error(r.error||'Coda locale non disponibile'));return;}const pending=r.pending;if(!Array.isArray(pending))throw Error('Risposta coda non valida');window.psNativePendingCount=pending.length;window.psNativeQueueReady=true;p.resolve(pending);}catch(_){}};\nfunction call(op,fields={}){\n return new Promise((resolve,reject)=>{\n  const id='outbox-'+Date.now()+'-'+(++seq);\n  const timer=setTimeout(()=>{calls.delete(id);window.psNativeQueueReady=false;reject(Error('Coda locale: risposta assente'));},10000);\n  calls.set(id,{resolve,reject,timer});\n  try{bridge.postMessage(JSON.stringify({id,op,...fields}));}catch(e){clearTimeout(timer);calls.delete(id);reject(e);}\n });\n}\nfunction ordered(fn){const next=serial.then(fn,fn);serial=next.catch(()=>{});return next;}\nasync function migration(token){\n if(imported)return;\n // Import only the old consent-enabled browser queue, never silently delete a pending record.\n if(hadConsent){\n  if(!original||typeof original.create!=='function')throw Error('Recupero precedente non verificabile');\n  const old=await original.create(),items=await old.load(token);\n  for(const payload of items){\n   await call('stage',{payload,import:true});\n   // The original copy may be retired only after the native atomic write succeeds.\n   await old.ack(token,payload.client_request_id);\n  }\n }\n imported=true;\n}\nconst nativeVault={\n create:async()=>({\n  load:token=>ordered(async()=>{await migration(token);return call('load');}),\n  add:(_token,payload)=>ordered(()=>call('stage',{payload})),\n  ack:(_token,requestId)=>ordered(()=>call('ack',{requestId})),\n  discard:()=>ordered(()=>call('discard'))\n })\n};\ntry{Object.defineProperty(window,'PSCaptureVault',{configurable:false,get:()=>nativeVault,set:v=>{original=v;}});}catch(_){window.psNativeQueueReady=false;return;}\nwindow.fetch=async function(input,options){\n let u;try{u=new URL(typeof input==='string'?input:input.url||String(input),location.href);}catch(_){return rawFetch(input,options);}\n if(u.origin!==location.origin||u.pathname!=='/api/jobs'||String(options?.method||input?.method||'GET').toUpperCase()!=='POST')return rawFetch(input,options);\n if(typeof options?.body!=='string')throw Error('Formato invio non supportato');\n const payload=JSON.parse(options.body),requestId=payload.client_request_id;\n // Serialize staging, transmission and receipt verification, including browser retries.\n window.psNativeOutboxBusy++;\n try{return await ordered(async()=>{\n  if(!imported)throw Error('Attendi il recupero della coda locale');\n  await call('stage',{payload});\n  const response=await rawFetch(input,options);\n  if(response.ok){\n   let receipt;try{receipt=await response.clone().json();}catch(_){throw Error('Ricevuta non leggibile: acquisizione conservata');}\n   await call('confirm',{requestId,receipt});\n  }else if([400,401,403,404,409,422].includes(response.status)){\n   await call('block',{requestId});\n  }\n  return response;\n });}finally{window.psNativeOutboxBusy--;}\n};\ndocument.addEventListener('DOMContentLoaded',()=>{\n const box=document.getElementById('captureRecovery'),discard=document.getElementById('captureDiscard');\n if(box){box.checked=true;box.disabled=true;const label=box.parentElement;if(label)for(const n of label.childNodes)if(n.nodeType===3)n.textContent=' Recupero cifrato Android attivo';}\n if(discard)discard.hidden=true;\n const status=document.getElementById('captureRecoveryStatus'),detail=document.getElementById('queuedDetail'),finish=document.getElementById('finishDescription');\n const update=()=>{if(status&&status.textContent.startsWith('Recupero cifrato attivo (30 minuti'))status.textContent='Recupero cifrato attivo sul tablet.';if(detail&&window.psNativeQueueReady)detail.textContent='Coda Android cifrata; invio alla postazione autorizzata.';if(finish&&finish.textContent.includes('entro 30 minuti'))finish.textContent='Acquisizione conservata nella coda cifrata del tablet. Verrà ritentata al ripristino del collegamento.';};\n if(status||detail||finish){const observer=new MutationObserver(update);for(const e of [status,detail,finish])if(e)observer.observe(e,{childList:true,characterData:true,subtree:true});update();}\n},{once:true});\n})();",encoding='utf-8')

p=java/'MainActivity.java'
edit(p,[
 ('private void openWeb(Pc pc){body.removeAllViews();web=new WebView(this);bindDraftVault(web,pc);','''private boolean bindOutbox(WebView view,Pc pc){
  if(!androidx.webkit.WebViewFeature.isFeatureSupported(androidx.webkit.WebViewFeature.WEB_MESSAGE_LISTENER)||!androidx.webkit.WebViewFeature.isFeatureSupported(androidx.webkit.WebViewFeature.DOCUMENT_START_SCRIPT))return false;
  try{
   CaptureOutbox outbox=new CaptureOutbox(this,pc.token,pc.keyPin.matches("[a-f0-9]{64}")?pc.keyPin:pc.pin);
   androidx.webkit.WebViewCompat.addWebMessageListener(view,"PatenteOutbox",Collections.singleton(pc.origin()),(sender,message,origin,mainFrame,reply)->{
    if(!mainFrame||sender!=web||active!=pc||!verified||!sameOrigin(origin.toString(),pc)||isFinishing())return;
    String raw=message.getData();if(raw==null||raw.length()>3*1024*1024)return;
    try{JSONObject req=new JSONObject(raw);String id=req.getString("id");if(!id.matches("[A-Za-z0-9-]{1,80}"))return;
     draftIO.execute(()->{JSONObject response;try{response=outbox.handle(req).put("ok",true).put("id",id);}catch(Exception e){response=new JSONObject();try{response.put("ok",false).put("id",id).put("error","Coda protetta: operazione non completata. Verifica diagnostica o pratica sul PC.");}catch(Exception ignored){}}
      final JSONObject result=response;runOnUiThread(()->{if(sender==web&&active==pc&&verified&&!isFinishing())try{reply.postMessage(result.toString());}catch(Exception ignored){}});
     });
    }catch(Exception ignored){}
   });
   androidx.webkit.WebViewCompat.addDocumentStartJavaScript(view,penAsset("capture-outbox.js"),Collections.singleton(pc.origin()));return true;
  }catch(Exception e){return false;}
 }
 private void openWeb(Pc pc){body.removeAllViews();web=new WebView(this);
  if(!bindOutbox(web,pc)){web.destroy();web=null;body.addView(label("Recupero cifrato non disponibile. Aggiorna Android System WebView prima di acquisire pratiche.",18));return;}
  bindDraftVault(web,pc);'''),
 ('window.psTabletIdle110(true)','window.psTabletIdle110(true,true)'),
 ('PatenteStudioAndroid/1.0.10','PatenteStudioAndroid/1.0.11')
])
p=assets/'recovery-guard.js'
s=p.read_text(encoding='utf-8')
assert "function(lock)" in s
s=s.replace("function(lock)","function(lock,allowQueued)")
s=s.replace("if(q.textContent.trim()!=='0'||!hidden(qBanner)||",'''const count=Number(q.textContent.trim());
 if(!Number.isInteger(count)||count<0||!window.psNativeQueueReady||window.psNativePendingCount!==count||window.psNativeOutboxBusy!==0)return false;
 if((count!==0&&(!allowQueued||hidden(qBanner)))||(count===0&&!hidden(qBanner))||''')
s=s.replace("if(rec.checked?!s.startsWith('Recupero cifrato attivo'):!s.startsWith('Disattivato:'))return false;","if(!rec.checked||(!s.startsWith('Recupero cifrato attivo')&&!(allowQueued&&count>0&&s.startsWith('Invio in attesa'))))return false;")
p.write_text(s,encoding='utf-8')
edit(java/'TabletUpdates.java',[('return "1.0.10";','return "1.0.11";')])
edit(root/'app/build.gradle',[("versionCode 11; versionName '1.0.10'","versionCode 12; versionName '1.0.11'")])
print("Experimental native outbox candidate prepared")


# Avoid repeated old-origin migration after successful transfer and DOM observer feedback.
p=assets/'capture-outbox.js'
s=p.read_text(encoding='utf-8')
old=""" if(hadConsent){
  if(!original||typeof original.create!=='function')throw Error('Recupero precedente non verificabile');"""
new=""" const marker='ps-native-outbox-import-v1';
 const digest=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(token))),b=>b.toString(16).padStart(2,'0')).join('');
 let migrated=false;try{migrated=localStorage.getItem(marker)===digest;}catch(_){}
 if(hadConsent&&!migrated){
  if(!original||typeof original.create!=='function')throw Error('Recupero precedente non verificabile');"""
assert old in s
s=s.replace(old,new,1)
s=s.replace(" imported=true;"," try{localStorage.setItem(marker,digest);}catch(_){}\n imported=true;",1)
s=s.replace("if(detail&&window.psNativeQueueReady)detail.textContent=","if(detail&&window.psNativeQueueReady&&detail.textContent!=='Coda Android cifrata; invio alla postazione autorizzata.')detail.textContent=")
p.write_text(s,encoding='utf-8')


# Conservative photographic compositing refinement, still candidate 1.0.11.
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
import hashlib
assert hashlib.sha256(s.encode('utf-8')).hexdigest()=='c1c5bea5b9094b43eaa8f34c3001d358c4205d56e39c52794ccf342cf3bd4e6b','Photo asset differs from tested candidate'
p.write_text(s,encoding='utf-8')
print("Tablet candidate photographic safety refinement; verified asset SHA256")
