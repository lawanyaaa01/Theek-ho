/** Makes a calendar file, so the phone's own calendar also reminds, even offline. */

import type { Visit } from "./types";

const ALARMS = ["-P1D", "-PT2H"];

const toUtcStamp = (value: Date) => value.toISOString().replace(/[-:]|\.\d{3}/g, "");
const escapeText = (text: string) =>
  text.replace(/[\\;,]/g, (character) => `\\${character}`).replace(/\r?\n/g, "\\n");

export function calendarFile(visit: Visit): string {
  const start = new Date(visit.starts_at);
  const end = new Date(start.getTime() + 60 * 60 * 1000);
  const title = escapeText(visit.title);
  return [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//TheekHo//Appointments//EN",
    "BEGIN:VEVENT",
    `UID:${visit.id}@theekho`,
    `DTSTAMP:${toUtcStamp(new Date())}`,
    `DTSTART:${toUtcStamp(start)}`,
    `DTEND:${toUtcStamp(end)}`,
    `SUMMARY:${title}`,
    `LOCATION:${escapeText(visit.place)}`,
    ...ALARMS.flatMap((trigger) => [
      "BEGIN:VALARM",
      "ACTION:DISPLAY",
      `DESCRIPTION:${title}`,
      `TRIGGER:${trigger}`,
      "END:VALARM",
    ]),
    "END:VEVENT",
    "END:VCALENDAR",
    "",
  ].join("\r\n");
}

export function downloadCalendarFile(visit: Visit) {
  const url = URL.createObjectURL(new Blob([calendarFile(visit)], { type: "text/calendar" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = "appointment.ics";
  link.click();
  URL.revokeObjectURL(url);
}
