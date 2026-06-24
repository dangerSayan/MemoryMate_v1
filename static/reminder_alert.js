document.addEventListener("DOMContentLoaded", () => {
  const isPatient = window.userRole === "patient"; // will define this variable in HTML
  if (!isPatient) return;

  // 🔔 Alert sound
  const alertSound = new Audio("/static/alert.mp3");

  // 🧠 Track already alerted reminders (avoid duplicates)
  let shownReminders = new Set();

  async function checkReminders() {
    try {
      const res = await fetch("/api/reminders_due");
      if (!res.ok) return;
      const reminders = await res.json();

      reminders.forEach((r) => {
        if (shownReminders.has(r.id)) return; // skip already shown

        // play sound
        alertSound.currentTime = 0;
        alertSound.play().catch(() => {});

        // voice alert
        const msg = new SpeechSynthesisUtterance(
          `Reminder: ${r.title}${r.notes ? ". " + r.notes : ""}`
        );
        msg.lang = "en-US";
        msg.rate = 1;
        window.speechSynthesis.cancel();
        window.speechSynthesis.speak(msg);

        // nice popup
        showReminderPopup(r.title, r.notes);

        shownReminders.add(r.id);
      });
    } catch (err) {
      console.error("Error fetching reminders:", err);
    }
  }

  // 🪄 Beautiful popup (no reload)
  function showReminderPopup(title, notes) {
    const popup = document.createElement("div");
    popup.className =
      "fixed top-6 right-6 bg-white shadow-2xl border border-indigo-300 rounded-xl p-4 w-72 z-50 animate-fadeIn";
    popup.innerHTML = `
      <h3 class="text-lg font-bold text-indigo-700 mb-2">🔔 Reminder</h3>
      <p class="font-medium text-gray-800">${title}</p>
      <p class="text-sm text-gray-600">${notes || ""}</p>
      <button class="mt-3 bg-indigo-600 text-white px-3 py-1 rounded-md hover:bg-indigo-700 transition">OK</button>
    `;

    popup.querySelector("button").addEventListener("click", () => {
      popup.remove();
    });

    document.body.appendChild(popup);
    setTimeout(() => popup.remove(), 10000); // auto remove after 10s
  }

  // check reminders every 10s
  setInterval(checkReminders, 10000);
  checkReminders();
});
