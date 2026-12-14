'use strict';
(() => {
  const button = document.getElementById('job-alert-button');
  const message = document.getElementById('job-alert-status');
  if (!button || !message) return;

  let sdk = null;
  let busy = false;

  function status(text) {
    message.textContent = text;
  }

  function refreshButton() {
    if (!sdk) return;
    if (!sdk.Notifications.isPushSupported()) {
      button.disabled = true;
      button.textContent = '🔔 Job Alerts';
      status('Web notifications are not supported in this browser. Try a supported browser.');
      return;
    }
    const subscribed = Boolean(sdk.User.PushSubscription.optedIn);
    button.disabled = busy;
    button.textContent = subscribed ? '🔕 Turn Off Job Alerts' : '🔔 Get Job Alerts';
    status(subscribed
      ? 'Job alerts are enabled on this browser. You can turn them off here.'
      : 'Get browser notifications about newly listed jobs. You can turn them off anytime.');
  }

  button.addEventListener('click', async () => {
    if (!sdk || busy) return;
    busy = true;
    button.disabled = true;
    let notice = '';
    try {
      if (sdk.User.PushSubscription.optedIn) {
        await sdk.User.PushSubscription.optOut();
        notice = 'Job alerts have been turned off for this browser.';
      } else if ('Notification' in window && Notification.permission === 'denied') {
        notice = 'Notifications are blocked. Allow them for tundekozma.com in your browser site settings.';
      } else {
        // Ask for browser permission only after a visitor clicks the button.
        if (!sdk.Notifications.permission) {
          await sdk.Notifications.requestPermission();
        }
        if (!sdk.Notifications.permission) {
          notice = 'Notifications were not enabled. You can try again using the button.';
        } else {
          if (!sdk.User.PushSubscription.optedIn) {
            await sdk.User.PushSubscription.optIn();
          }
          notice = sdk.User.PushSubscription.optedIn
            ? 'Job alerts are enabled for this browser.'
            : 'Permission granted. Your browser is finishing the subscription; please check again shortly.';
        }
      }
    } catch (error) {
      console.error('Job alerts:', error);
      notice = 'Could not update notifications. Please check your browser settings and try again.';
    } finally {
      busy = false;
      refreshButton();
      if (notice) status(notice);
    }
  });

  window.OneSignalDeferred = window.OneSignalDeferred || [];
  window.OneSignalDeferred.push(async (OneSignal) => {
    try {
      await OneSignal.init({
        appId: '3480f87b-b423-483b-a045-3214bf981f2d',
        serviceWorkerPath: '/OneSignalSDKWorker.js',
        notifyButton: { enable: false },
        welcomeNotification: { disable: true },
        autoResubscribe: true,
        promptOptions: { slidedown: { prompts: [{ type: 'push', autoPrompt: false }] } }
      });
      sdk = OneSignal;
      OneSignal.User.PushSubscription.addEventListener('change', refreshButton);
      OneSignal.Notifications.addEventListener('permissionChange', refreshButton);
      refreshButton();
    } catch (error) {
      console.error('Job alerts initialization:', error);
      button.disabled = true;
      const cause = String(error && (error.message || error) || '');
      if (/origin|domain|site url|siteurl|site name|web platform|not configured|configuration|app id|invalid app/i.test(cause)) {
        status('OneSignal web setup is not ready. In OneSignal, open Push & in-app setup → Web and confirm Web is active and the Site URL is https://www.tundekozma.com.');
      } else {
        status('Job alerts could not start. Please check that the Web platform is active in OneSignal (Push & in-app setup → Web), then reload this page.');
      }
    }
  });
})();