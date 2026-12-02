#!/usr/bin/env python3
"""Candidate build only; no release or signing operations."""
import pathlib, sys, hashlib, zipfile, re
source=pathlib.Path(sys.argv[1])
root=pathlib.Path(sys.argv[2])
assert hashlib.sha256(source.read_bytes()).hexdigest()=="64075fbcd8b87ad6b256dc5aed490be90e591e58c80c31bff2f8aef4aaf86ce5"
with zipfile.ZipFile(source) as z:
    assert z.testzip() is None
    for p in z.namelist():
        assert (root/p).resolve().is_relative_to(root.resolve())
    z.extractall(root)
def change(s,a,b):
    if s.count(a)!=1: raise RuntimeError("Unexpected source: "+a[:100])
    return s.replace(a,b,1)
def edit(p,changes):
    p=root/p
    s=p.read_text()
    for a,b in changes:s=change(s,a,b)
    p.write_text(s)
java=pathlib.Path("app/src/main/java/it/jorrob/patentetab")
edit(pathlib.Path("app/build.gradle"),[("versionCode 16","versionCode 17"),("versionName '1.0.15'","versionName '1.0.16'")])
edit(pathlib.Path("app/src/main/assets/photo-background.js"),[
("  let r;\n  try{r=segmentChecked(model,attempt===0?src:psRetryInput(src));return fn(r);}","  let r,alternate;\n  try{alternate=attempt===0?src:psRetryInput(src);r=segmentChecked(model,alternate);return fn(r);}"),
("  finally{releaseResult(r);}","  finally{releaseResult(r);if(alternate&&alternate!==src){alternate.width=0;alternate.height=0;}}")])
# Preserve original transfer authentication and signature validation; unique file per transfer.
p=root/java/"TabletUpdates.java"
s=p.read_text()
s=change(s,'return "1.0.15";','return "1.0.16";')
s=change(s,'f=new File(dir,"update.apk");if(f.exists()&&!f.delete())throw new IOException("File occupato");','f=File.createTempFile("update-",".apk",dir);')
s=change(s,'long total=0;HttpsURLConnection c=get(name);','long total=0;int lastPercent=-1;HttpsURLConnection c=get(name);')
s=change(s,'final long count=total;ui(()->{if(progress!=null){progress.setProgress((int)(100*count/size));progress.setMessage(String.format(Locale.ITALY,"Scaricati %.2f / %.2f MB",count/1048576d,size/1048576d));}});','int percent=(int)(100L*total/size);if(percent>lastPercent&&percent<100){lastPercent=percent;final long count=total;ui(()->{if(progress!=null&&!cancelled){progress.setProgress(percent);progress.setMessage(String.format(Locale.ITALY,"Scaricati %.2f / %.2f MB",count/1048576d,size/1048576d));}});}')
s=change(s,'if(total!=size||!hex(digest.digest()).equalsIgnoreCase(sha))throw new SecurityException("Impronta non corrispondente");ui(()->{if(progress!=null)progress.setMessage("Verifica firma applicazione…");});','if(total!=size||!hex(digest.digest()).equalsIgnoreCase(sha))throw new SecurityException("Impronta non corrispondente");ui(()->{if(progress!=null){progress.setProgress(100);progress.setMessage("Verifica firma applicazione…");}});')
s=change(s,'p.versionCode<=old.versionCode||p.signatures==null||old.signatures==null||!Arrays.equals(p.signatures,old.signatures)','p.versionCode<=old.versionCode||!v.equals(p.versionName)||p.signatures==null||old.signatures==null||p.signatures.length==0||old.signatures.length==0||!Arrays.equals(p.signatures,old.signatures)')
s=change(s,'final File apk=f;ui(()->{dismiss();busy=false;if(cancelled){apk.delete();return;}pending=apk;install();});','final File apk=f;a.runOnUiThread(()->{if(closed||a.isFinishing()){apk.delete();return;}dismiss();busy=false;if(cancelled){apk.delete();return;}pending=apk;install();});')
p.write_text(s)
p=root/java/"MainActivity.java";s=p.read_text()
s=change(s,'PatenteStudioAndroid/1.0.15','PatenteStudioAndroid/1.0.16')
s=change(s,' private ValueCallback<Uri[]> chooser; private Uri photoUri; private File photoFile;', ''' private ValueCallback<Uri[]> chooser; private Uri photoUri; private File photoFile;
 private final CaptureTicket captureTicket=new CaptureTicket();
 private WebView chooserOwner;private Pc chooserPc;private int chooserGeneration=-1;
 private boolean capturePermissionPending=false,launchingChooser=false;
 private boolean validChooser(){return chooser!=null&&chooserOwner==web&&chooserPc==active&&verified&&chooserGeneration==generation&&!isFinishing()&&web!=null&&sameOrigin(web.getUrl(),active);}
 private void clearChooser(){chooser=null;chooserOwner=null;chooserPc=null;chooserGeneration=-1;}
 private int nextCaptureRequest()throws IOException{
  int next=prefs.getInt("native-request-next",CaptureTicket.FIRST);
  if(!CaptureTicket.reserved(next))throw new IOException("Limite richieste raggiunto");
  if(!prefs.edit().putInt("native-request-next",next+1).commit())throw new IOException("Archivio richieste non disponibile");
  return next;
 }
 private void launchCapture(Intent intent)throws Exception{
  if(!validChooser()||captureTicket.busy()||launchingChooser)throw new IOException("Acquisizione non più valida");
  int code=nextCaptureRequest();captureTicket.begin(code,generation);launchingChooser=true;
  try{startActivityForResult(intent,code);}catch(Exception e){captureTicket.finish(code,generation);throw e;}finally{launchingChooser=false;}
 }''')
s=change(s,'if(chooser!=null){chooser.onReceiveValue(null);chooser=null;}if(web!=null){web.stopLoading();web.destroy();web=null;}','cancelChooser();if(web!=null){web.stopLoading();web.destroy();web=null;}')
s=change(s,'if(!verified||active!=pc){callback.onReceiveValue(null);return true;}if(chooser!=null)chooser.onReceiveValue(null);chooser=callback;', 'if(!verified||active!=pc||w!=web||!sameOrigin(w.getUrl(),pc)||chooser!=null||captureTicket.busy()||capturePermissionPending||launchingChooser){callback.onReceiveValue(null);return true;}chooser=callback;chooserOwner=w;chooserPc=pc;chooserGeneration=generation;')
s=change(s,'(d,i)->{if(i==0){if(checkSelfPermission(Manifest.permission.CAMERA)==PackageManager.PERMISSION_GRANTED)captureNative();else requestPermissions(new String[]{Manifest.permission.CAMERA},303);}else pickNative();}).setOnCancelListener(d->cancelChooser())', '(d,i)->{if(chooser!=callback||!validChooser())return;if(i==0){if(checkSelfPermission(Manifest.permission.CAMERA)==PackageManager.PERMISSION_GRANTED)captureNative();else{capturePermissionPending=true;try{requestPermissions(new String[]{Manifest.permission.CAMERA},303);}catch(Exception e){capturePermissionPending=false;cancelChooser();}}}else pickNative();}).setOnCancelListener(d->{if(chooser==callback)cancelChooser();})')
s=change(s,' private void cancelChooser(){if(chooser!=null){chooser.onReceiveValue(null);chooser=null;}}',' private void cancelChooser(){captureTicket.invalidate();ValueCallback<Uri[]> current=chooser;clearChooser();if(current!=null)current.onReceiveValue(null);}')
s=change(s,' private void pickNative(){try{photoUri=null;Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("image/*").addCategory(Intent.CATEGORY_OPENABLE);startActivityForResult(i,PICK);}catch(Exception e){cancelChooser();}}',' private void pickNative(){try{if(!validChooser())throw new IOException("Pratica non più attiva");photoUri=null;Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("image/*").addCategory(Intent.CATEGORY_OPENABLE);launchCapture(i);}catch(Exception e){cancelChooser();}}')
s=change(s,'private void captureNative(){try{if(getCacheDir()', 'private void captureNative(){try{if(!validChooser()||captureTicket.busy())throw new IOException("Pratica non più attiva");if(getCacheDir()')
s=change(s,'startActivityForResult(i,PICK);}catch(Exception e){cancelChooser();Toast.makeText(this,"Fotocamera non disponibile: usa Scegli una foto",Toast.LENGTH_LONG).show();}}','launchCapture(i);}catch(Exception e){if(photoFile!=null&&!captureTicket.busy()){photoFile.delete();photoFile=null;photoUri=null;}cancelChooser();Toast.makeText(this,"Fotocamera non disponibile: usa Scegli una foto",Toast.LENGTH_LONG).show();}}')
s=change(s,'if(request==PICK&&chooser!=null){Uri u=result==RESULT_OK?(data!=null&&data.getData()!=null?data.getData():photoUri):null;chooser.onReceiveValue(u==null?null:new Uri[]{u});chooser=null;photoUri=null;if(u==null&&photoFile!=null){photoFile.delete();photoFile=null;}}','''if(CaptureTicket.reserved(request)){
  if(!captureTicket.matches(request))return;
  boolean deliver=captureTicket.finish(request,generation)&&validChooser();
  if(!deliver){cancelChooser();return;}
  Uri u=null;if(result==RESULT_OK){if(photoUri!=null){try{if(jpegComplete(photoFile))u=photoUri;}catch(IOException ignored){}}else if(data!=null)u=data.getData();}
  ValueCallback<Uri[]> cb=chooser;clearChooser();photoUri=null;
  if(u==null&&photoFile!=null){photoFile.delete();photoFile=null;}
  cb.onReceiveValue(u==null?null:new Uri[]{u});
 }''')
s=change(s,'if(req==303){if(chooser!=null&&verified&&grants.length>0&&grants[0]==PackageManager.PERMISSION_GRANTED)captureNative();else cancelChooser();return;}','if(req==303){boolean requested=capturePermissionPending;capturePermissionPending=false;if(requested&&validChooser()&&grants.length>0&&grants[0]==PackageManager.PERMISSION_GRANTED)captureNative();else cancelChooser();return;}')
s=change(s,'if(w==null||!verified||!initialPageLoaded||!sameOrigin(w.getUrl(),pc)||chooser!=null||pendingCamera!=null)', 'if(w==null||!verified||!initialPageLoaded||!sameOrigin(w.getUrl(),pc)||chooser!=null||pendingCamera!=null||captureTicket.busy()||capturePermissionPending)')
s=change(s,'&&chooser==null&&pendingCamera==null)allowed.run()', '&&chooser==null&&pendingCamera==null&&!captureTicket.busy()&&!capturePermissionPending)allowed.run()')
s=change(s,'     draftIO.execute(()->{JSONObject response=new JSONObject();','     final File capturedAtRequest=photoFile;final int draftEpoch=generation;\n     draftIO.execute(()->{JSONObject response=new JSONObject();')
s=change(s,'response.optBoolean("empty")&&chooser==null&&photoFile!=null','response.optBoolean("empty")&&chooser==null&&photoFile!=null&&photoFile==capturedAtRequest&&generation==draftEpoch&&!captureTicket.busy()')
s=change(s,' private void cancelChooser(){',''' private static boolean jpegComplete(File f)throws IOException{
  if(f==null||!f.isFile()||f.length()<4||f.length()>15L*1024*1024)return false;
  try(RandomAccessFile r=new RandomAccessFile(f,"r")){if(r.readUnsignedShort()!=0xffd8)return false;r.seek(r.length()-2);return r.readUnsignedShort()==0xffd9;}
 }
 private void cancelChooser(){''')
p.write_text(s)
(root/java/"CaptureTicket.java").write_text('''package it.jorrob.patentetab;
final class CaptureTicket {
 static final int FIRST=1000, LAST=49000;
 private int request=-1, generation=-1;
 private boolean live;
 static boolean reserved(int code){return code>=FIRST&&code<=LAST;}
 boolean busy(){return request!=-1;}
 void begin(int code,int epoch){
  if(busy()||!reserved(code))throw new IllegalStateException("Invalid capture");
  request=code;generation=epoch;live=true;
 }
 void invalidate(){live=false;}
 boolean finish(int code,int epoch){
  if(code!=request)return false;
  boolean deliver=live&&epoch==generation;
  request=-1;generation=-1;live=false;return deliver;
 }
 boolean matches(int code){return request==code&&busy();}
}
''')
print("Candidate source prepared; no signing or publication performed.")
