import { $, post, withLoading } from './util.js';
import { errorText, tell } from './dialogs.js';

// Android's "Sign in to Wi-Fi network" window is a WebView ("; wv)" in its
// user agent) and has no file picker. There, offer to connect the phone, after
// which Chrome can open Map Box. "#signin" at the end of the address shows the
// banner anywhere, for testing.
const inSignInWindow = navigator.userAgent.includes('; wv)') || location.hash === '#signin';

if (inSignInWindow) {
  $('signin-banner').hidden = false;
  $('signin-connect').addEventListener('click', async e => {
    const res = await withLoading(e.currentTarget, 'Connecting...', () => post('/connect'));
    if (res?.ok) {
      $('signin-ask').hidden = true;
      $('signin-done').hidden = false;
    } else {
      await tell('Could not connect', await errorText(res));
    }
  });
}
