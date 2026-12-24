// Formatting helpers (NFR-03). All user-visible Persian copy and numerals come from
// content/fa.ts or Intl('fa-IR'); no Persian literals live in this file.
// Dates are stored UTC and displayed in Asia/Tehran with the Jalali calendar via fa-IR.

import { fa } from '../content/fa';

const TZ = 'Asia/Tehran';

const faInt = new Intl.NumberFormat('fa-IR');
const faIntPlain = new Intl.NumberFormat('fa-IR', { useGrouping: false });
const faPad2 = new Intl.NumberFormat('fa-IR', { minimumIntegerDigits: 2, useGrouping: false });
const faRating = new Intl.NumberFormat('fa-IR', { minimumFractionDigits: 1, maximumFractionDigits: 1 });

const faWeekday = new Intl.DateTimeFormat('fa-IR', { timeZone: TZ, calendar: 'persian', weekday: 'long' });
const faDayMonth = new Intl.DateTimeFormat('fa-IR', { timeZone: TZ, calendar: 'persian', day: 'numeric', month: 'long' });
const faDayMonthYear = new Intl.DateTimeFormat('fa-IR', {
  timeZone: TZ,
  calendar: 'persian',
  day: 'numeric',
  month: 'long',
  year: 'numeric',
});
const faTime = new Intl.DateTimeFormat('fa-IR', {
  timeZone: TZ,
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
});
const enDayKey = new Intl.DateTimeFormat('en-CA', { timeZone: TZ, year: 'numeric', month: '2-digit', day: '2-digit' });

// Latin digits, derived from the Intl formatter so no Persian literals are needed here.
const PERSIAN_DIGITS = Array.from({ length: 10 }, (_, i) => faIntPlain.format(i));
const PERSIAN_DIGIT_RE = new RegExp(`[${PERSIAN_DIGITS.join('')}]`, 'g');
export const toLatinDigits = (value: string): string =>
  value.replace(PERSIAN_DIGIT_RE, (d) => String(PERSIAN_DIGITS.indexOf(d)));

// Persian digits for plain counts, with or without thousands grouping.
export const faNumber = (n: number): string => faInt.format(n);
export const faCount = (n: number): string => faIntPlain.format(n);
// Zero-padded Persian digits (mm:ss countdown).
export const faPad = (n: number): string => faPad2.format(n);
// Rating out of 5 with one Persian decimal digit.
export const faRatingValue = (n: number): string => faRating.format(n);

// Price in Toman with Persian thousands separator and the currency word.
export const faToman = (n: number): string => `${faInt.format(n)} ${fa.common.currency}`;
// Price number only (Persian digits + separator), for composed price-range strings.
export const faTomanValue = (n: number): string => faInt.format(n);

export const faWeekdayOf = (iso: string): string => faWeekday.format(new Date(iso));
export const faDayMonthOf = (iso: string): string => faDayMonth.format(new Date(iso));
export const faDateOf = (iso: string): string => faDayMonthYear.format(new Date(iso));
// Weekday + Jalali date, e.g. weekday name then day and month in fa-IR.
export const faWeekdayDateOf = (iso: string): string => `${faWeekday.format(new Date(iso))} ${faDayMonth.format(new Date(iso))}`;
// Local clock time in Tehran (24h, Persian digits).
export const faTimeOf = (iso: string): string => faTime.format(new Date(iso));
// Stable grouping key for showtimes by Tehran calendar day (Latin digits, YYYY-MM-DD).
export const dayKeyOf = (iso: string): string => enDayKey.format(new Date(iso));

// mm:ss with Persian digits for remaining milliseconds (clamped at 0).
export const faCountdown = (remainingMs: number): string => {
  const totalSeconds = Math.max(0, Math.floor(remainingMs / 1000));
  const m = Math.floor(totalSeconds / 60);
  const s = totalSeconds % 60;
  return `${faPad(m)}:${faPad(s)}`;
};

// Seat label for display (template lives in content/fa.ts).
export const faSeatLabel = (row: number, seat: number): string => fa.seatMap.seatLabel(faCount(row), faCount(seat));
// Short seat label for summaries.
export const faSeatShort = (row: number, seat: number): string => fa.seatMap.seatShort(faCount(row), faCount(seat));
// Contract seat id (e.g. R3-S7) rendered with Persian digits; unknown formats pass through.
export const faSeatIdShort = (seatId: string): string => {
  const m = /^R(\d+)-S(\d+)$/.exec(seatId);
  return m ? faSeatShort(Number(m[1]), Number(m[2])) : seatId;
};

export const faDuration = (minutes: number): string => fa.common.minutesShort(faCount(minutes));

// Join list items with the Persian list separator from content/fa.ts.
export const faList = (items: string[]): string => items.join(fa.common.seatSeparator);
