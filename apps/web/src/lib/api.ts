// The only fetch wrapper for CineTicket. Contract: api/cinema-ticket/openapi.yaml v1.0.0.
// - Cookie auth: credentials: 'same-origin' (HttpOnly ct_session; no CORS, no CSRF token).
// - Mutating requests send Content-Type: application/json (CSRF stance, architecture §7).
// - Non-2xx responses use {error:{code,message,details}}; code is mapped to Persian copy
//   (content/fa.ts). The English `message` is diagnostic only and is never shown to users.

import { fa } from '../content/fa';
import type {
  Booking,
  CreateHoldRequest,
  ErrorCode,
  ErrorDetail,
  ErrorEnvelope,
  Hold,
  LoginRequest,
  MovieDetail,
  MovieSummary,
  RegisterRequest,
  SeatMap,
  SeatTakenDetails,
  User,
} from './types';

export class ApiError extends Error {
  readonly code: ErrorCode | 'NETWORK_ERROR' | 'UNKNOWN';
  readonly status: number;
  readonly details: SeatTakenDetails;
  readonly userMessage: string;

  constructor(code: ErrorCode | 'NETWORK_ERROR' | 'UNKNOWN', status: number, details: SeatTakenDetails = {}) {
    super(code);
    this.name = 'ApiError';
    this.code = code;
    this.status = status;
    this.details = details;
    this.userMessage = apiErrorMessage(code);
  }
}

export const apiErrorMessage = (code: ErrorCode | 'NETWORK_ERROR' | 'UNKNOWN'): string =>
  fa.errors[code as keyof typeof fa.errors] ?? fa.errors.UNKNOWN;

export const messageForError = (err: unknown): string => {
  if (err instanceof ApiError) return err.userMessage;
  return fa.common.genericError;
};

const isErrorEnvelope = (body: unknown): body is ErrorEnvelope => {
  if (typeof body !== 'object' || body === null) return false;
  const e = (body as { error?: unknown }).error;
  return typeof e === 'object' && e !== null && typeof (e as ErrorDetail).code === 'string';
};

interface RequestOptions {
  method?: 'GET' | 'POST' | 'DELETE';
  body?: unknown;
  signal?: AbortSignal;
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', body, signal } = options;
  const headers: HeadersInit = { Accept: 'application/json' };
  let payload: string | undefined;
  if (method !== 'GET') {
    // CSRF stance: JSON content-type is required on every mutating request.
    headers['Content-Type'] = 'application/json';
    payload = body === undefined ? '{}' : JSON.stringify(body);
  }

  let res: Response;
  try {
    res = await fetch(path, {
      method,
      headers,
      body: payload,
      credentials: 'same-origin',
      cache: 'no-store',
      signal,
    });
  } catch (err) {
    if (signal?.aborted) throw err;
    throw new ApiError('NETWORK_ERROR', 0);
  }

  if (res.status === 204) {
    // Drain and return an empty object for typed callers that do not read a body.
    return undefined as T;
  }

  let json: unknown = null;
  try {
    json = await res.json();
  } catch {
    json = null;
  }

  if (!res.ok) {
    if (isErrorEnvelope(json)) {
      const detail = json.error;
      throw new ApiError(detail.code, res.status, (detail.details ?? {}) as SeatTakenDetails);
    }
    throw new ApiError('UNKNOWN', res.status);
  }

  return json as T;
}

export const api = {
  health: () => request<{ status: 'ok' }>('/api/health'),

  movies: (signal?: AbortSignal) => request<{ movies: MovieSummary[] }>('/api/movies', { signal }),
  movie: (movieId: string | number, signal?: AbortSignal) =>
    request<MovieDetail>(`/api/movies/${encodeURIComponent(String(movieId))}`, { signal }),
  showtime: (showtimeId: string | number, signal?: AbortSignal) =>
    request<SeatMap['showtime']>(`/api/showtimes/${encodeURIComponent(String(showtimeId))}`, { signal }),
  seatMap: (showtimeId: string | number, signal?: AbortSignal) =>
    request<SeatMap>(`/api/showtimes/${encodeURIComponent(String(showtimeId))}/seats`, { signal }),

  register: (body: RegisterRequest) => request<{ user: User }>('/api/auth/register', { method: 'POST', body }),
  login: (body: LoginRequest) => request<{ user: User }>('/api/auth/login', { method: 'POST', body }),
  logout: () => request<void>('/api/auth/logout', { method: 'POST' }),
  me: (signal?: AbortSignal) => request<{ user: User }>('/api/auth/me', { signal }),

  createHold: (body: CreateHoldRequest) => request<Hold>('/api/holds', { method: 'POST', body }),
  hold: (holdId: string, signal?: AbortSignal) =>
    request<Hold>(`/api/holds/${encodeURIComponent(holdId)}`, { signal }),
  releaseHold: (holdId: string) => request<Hold>(`/api/holds/${encodeURIComponent(holdId)}`, { method: 'DELETE' }),
  payHold: (holdId: string) =>
    request<Booking>(`/api/holds/${encodeURIComponent(holdId)}/pay`, { method: 'POST', body: {} }),

  bookings: (signal?: AbortSignal) => request<{ bookings: Booking[] }>('/api/bookings', { signal }),
  booking: (bookingId: string, signal?: AbortSignal) =>
    request<Booking>(`/api/bookings/${encodeURIComponent(bookingId)}`, { signal }),
};
