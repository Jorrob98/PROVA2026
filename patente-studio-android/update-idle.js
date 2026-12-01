(()=>{
 'use strict';
 try{
  const by=id=>document.getElementById(id), hidden=e=>!!e&&e.classList.contains('hidden');
  const root=by('captureScreen'),page=root?.querySelector('.capture-step[data-page="0"]');
  const surname=by('surname'),first=by('firstName'),count=by('queuedCount'),queue=by('queuedBanner'),editor=by('photoEditor'),camera=by('cameraVideo'),confirm=by('icaoConfirm'),next=by('toSignature'),claim=by('psClaimCode'),claimButton=by('psClaimButton'),recovery=by('captureRecoveryStatus');
  if(!root||hidden(root)||!page||hidden(page)||!surname||!first||!count||!queue||!editor||!camera||!confirm||!next)return false;
  if(root.querySelectorAll('.capture-step:not(.hidden)').length!==1||surname.value.trim()||first.value.trim()||count.textContent.trim()!=='0'||!hidden(queue)||!hidden(editor)||camera.srcObject||confirm.checked||!next.disabled)return false;
  if(claim&&claim.value.trim()||claimButton&&claimButton.disabled)return false;
  // Unknown recovery state is not permission to install.
  if(!recovery||!recovery.textContent.trim().match(/^(Recupero cifrato attivo|Disattivato:)/))return false;
  return true;
 }catch(_){return false;}
})();
