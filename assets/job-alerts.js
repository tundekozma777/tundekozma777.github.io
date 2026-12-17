'use strict';
(() => {
  const button = document.getElementById('job-alert-button');
  const message = document.getElementById('job-alert-status');
  const cancel = document.getElementById('cancel-alert-setup');
  if (!button || !message) return;

  const key = 'tk-push-consent-v1';
  let sdk = null, loading = null, busy = false;
  const readChoice = () => {
    try { return localStorage.getItem(key) === 'yes'; } catch (_) { return false; }
  };
  const saveChoice = (yes) => {
    try { if (yes) localStorage.setItem(key, 'yes'); else localStorage.removeItem(key); } catch (_) {}
  };
  const supported = () => 'Notification' in window && 'serviceWorker' in navigator && 'PushManager' in window;
  function status(text) {
    const link = document.createElement('a');
    link.href = '/privacy.html'; link.textContent = 'Privacy & alerts settings';
    link.style.textDecoration = 'underline';
    message.replaceChildren(text + ' ', link, '.');
  }
  function idle() {
    button.disabled = !supported();
    button.textContent = supported() && Notification.permission === 'granted'
      ? '🔔 Manage Job Alerts' : '🔔 Get Job Alerts';
    status(supported()
      ? 'Optional: set up or manage alerts with OneSignal, which processes browser and subscription information. You can turn alerts off anytime.'
      : 'Browser notifications are not supported here. You can still browse all jobs.');
  }
  function refreshButton() {
    if (!sdk) return;
    if (!sdk.Notifications.isPushSupported()) {
      button.disabled = true; status('Browser notifications are not supported here.'); return;
    }
    const subscribed = Boolean(sdk.User.PushSubscription.optedIn);
    if (cancel) { cancel.hidden = subscribed; cancel.disabled = busy; }
    button.disabled = busy;
    button.textContent = subscribed ? '🔕 Turn Off Job Alerts' : '🔔 Enable Job Alerts';
    status(subscribed
      ? 'Job alerts are enabled on this browser. You can turn them off here.'
      : 'Click Enable Job Alerts, then allow notifications in your browser. You may instead leave alerts disabled.');
  }
  // No third-party SDK is requested until someone explicitly chooses alerts,
  // or returns with their previously saved alert preference.
  function initialize() {
    if (sdk) return Promise.resolve(sdk);
    if (loading) return loading;
    loading = new Promise((resolve, reject) => {
      const script = document.createElement('script');
      script.src = 'https://cdn.onesignal.com/sdks/web/v16/OneSignalSDK.page.js';
      script.async = true;
      window.OneSignalDeferred = window.OneSignalDeferred || [];
      let expired = false;
      const timer = setTimeout(() => {
        expired = true; script.remove(); reject(new Error('SDK timeout'));
      }, 20000);
      window.OneSignalDeferred.push(async OneSignal => {
        if (expired) return;
        try {
          OneSignal.setConsentRequired(true);
          OneSignal.setConsentGiven(true);
          await OneSignal.init({
            appId: '3480f87b-b423-483b-a045-3214bf981f2d',
            serviceWorkerPath: '/OneSignalSDKWorker.js',
            notifyButton: { enable: false },
            welcomeNotification: { disable: true },
            autoResubscribe: false,
            promptOptions: { slidedown: { prompts: [{ type: 'push', autoPrompt: false }] } }
          });
          if (expired) return;
          clearTimeout(timer);
          sdk = OneSignal;
          sdk.User.PushSubscription.addEventListener('change', refreshButton);
          sdk.Notifications.addEventListener('permissionChange', refreshButton);
          resolve(sdk);
        } catch (error) { clearTimeout(timer); reject(error); }
      });
      script.onerror = () => { expired = true; clearTimeout(timer); script.remove(); reject(new Error('SDK could not load')); };
      document.head.append(script);
    });
    return loading;
  }
  if (cancel) cancel.addEventListener('click', async () => {
    if (!sdk || busy) return;
    busy = true; cancel.disabled = true; button.disabled = true;
    try {
      if (sdk.User.PushSubscription.optedIn) await sdk.User.PushSubscription.optOut();
      saveChoice(false); sdk.setConsentGiven(false); location.reload();
    } catch (error) { busy = false; refreshButton(); status('Could not turn off alerts. Please block notifications in browser settings.'); }
  });
  button.addEventListener('click', async () => {
    if (busy || !supported()) return;
    if (!sdk && Notification.permission === 'denied') {
      saveChoice(false);
      status('Notifications are blocked. You can change this in your browser site settings.');
      return;
    }
    busy = true; button.disabled = true;
    try {
      if (!sdk) {
        status('Loading optional notification settings…');
        await initialize();
        if (sdk.User.PushSubscription.optedIn) saveChoice(true);
        refreshButton();
        // Keep permission requests on a fresh user gesture, including Safari.
        return;
      }
      if (sdk.User.PushSubscription.optedIn) {
        await sdk.User.PushSubscription.optOut();
        saveChoice(false);
        sdk.setConsentGiven(false);
        // Reload without loading OneSignal, stopping future page-side collection.
        location.reload();
        return;
      }
      if (Notification.permission === 'denied') {
        saveChoice(false); sdk.setConsentGiven(false);
        status('Notifications are blocked. Change browser settings to enable them.');
        return;
      }
      if (!sdk.Notifications.permission) await sdk.Notifications.requestPermission();
      if (sdk.Notifications.permission && !sdk.User.PushSubscription.optedIn) {
        await sdk.User.PushSubscription.optIn();
      }
      if (sdk.Notifications.permission) {
        saveChoice(true); refreshButton();
        if (!sdk.User.PushSubscription.optedIn) status('Permission granted. The subscription may take a moment to finish; check again shortly.');
      } else {
        saveChoice(false);
        sdk.setConsentGiven(false);
        location.reload();
      }
    } catch (error) {
      console.error('Job alerts:', error);
      busy = false; if (sdk) refreshButton(); else button.disabled = false;
      status('Could not update alerts. Reload the page or use browser notification settings.');
      return;
    } finally { busy = false; if (sdk) { button.disabled = false; if (cancel) cancel.disabled = false; } else button.disabled = false; }
  });
  idle();
  if (readChoice() && supported() && Notification.permission === 'granted') {
    busy = true; button.disabled = true;
    initialize().then(refreshButton).catch(() => {
      status('Could not load alerts. You can disable notifications in browser site settings.');
    }).finally(() => { busy = false; if (sdk) refreshButton(); else button.disabled = false; });
  } else if (readChoice()) { saveChoice(false); }
})();
