// 푸시에는 내용이 없고, 새 메시지가 있다는 신호만 옵니다.
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (e) => e.waitUntil(self.clients.claim()));

self.addEventListener('push', (e) => {
  e.waitUntil(self.registration.showNotification('채팅', {
    body: '새 메시지가 왔습니다',
    tag: 'chat',
    renotify: true,
    vibrate: [200, 100, 200],
  }));
});

self.addEventListener('notificationclick', (e) => {
  e.notification.close();
  e.waitUntil((async () => {
    const saved = await (await caches.open('chat-alert')).match('app-url');
    await self.clients.openWindow(saved ? await saved.text() : './');
  })());
});
