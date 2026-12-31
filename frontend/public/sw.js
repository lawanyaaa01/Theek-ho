/* Shows a reminder when the server sends one, and opens the right page when it is tapped. */

self.addEventListener("push", (event) => {
  const message = event.data.json();
  event.waitUntil(
    self.registration.showNotification(message.title, {
      body: message.body,
      data: { link: message.link },
      icon: "/icon.svg",
      requireInteraction: true,
    }),
  );
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const url = new URL(event.notification.data.link, self.location.origin).href;
  event.waitUntil(
    self.clients.matchAll({ type: "window" }).then((windows) => {
      const openWindow = windows[0];
      return openWindow
        ? openWindow.focus().then(() => openWindow.navigate(url))
        : self.clients.openWindow(url);
    }),
  );
});
