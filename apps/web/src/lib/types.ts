// Types mirroring api/cinema-ticket/openapi.yaml v1.0.0 (FROZEN). Keep in sync with the contract only.

export type ErrorCode =
  | 'VALIDATION_ERROR'
  | 'UNAUTHENTICATED'
  | 'INVALID_CREDENTIALS'
  | 'EMAIL_TAKEN'
  | 'NOT_FOUND'
  | 'SEAT_TAKEN'
  | 'HOLD_EXPIRED'
  | 'HOLD_ALREADY_PAID'
  | 'HOLD_LIMIT_EXCEEDED'
  | 'PAYMENT_FAILED'
  | 'SHOWTIME_PAST'
  | 'RATE_LIMITED'
  | 'FORBIDDEN'
  | 'INTERNAL_ERROR';

export interface ErrorDetail {
  code: ErrorCode;
  message: string;
  details?: Record<string, unknown>;
}

export interface ErrorEnvelope {
  error: ErrorDetail;
}

export interface User {
  id: number;
  display_name: string;
  email: string;
}

export interface RegisterRequest {
  display_name: string;
  email: string;
  password: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface MovieSummary {
  id: number;
  slug: string;
  title: string;
  genre: string;
  duration_minutes: number;
  rating: number;
  poster_url: string;
}

export interface Showtime {
  id: number;
  movie_id: number;
  hall: string;
  starts_at: string;
  is_past: boolean;
  total_seats: number;
  available_seats: number;
  held_seats: number;
  sold_seats: number;
  price_min: number;
  price_max: number;
}

export interface ShowtimeDetail extends Showtime {
  movie_title: string;
  movie_poster_url: string;
}

export interface MovieDetail {
  id: number;
  slug: string;
  title: string;
  synopsis: string;
  director: string;
  cast: string[];
  genre: string;
  duration_minutes: number;
  rating: number;
  poster_url: string;
  upcoming_showtimes: Showtime[];
}

export type SeatTier = 'standard' | 'vip';
export type SeatState = 'available' | 'held' | 'sold';

export interface SeatStateItem {
  seat_id: string;
  row: number;
  seat: number;
  tier: SeatTier;
  price: number;
  state: SeatState;
  held_by_me: boolean;
  hold_id: string | null;
}

export interface SeatMap {
  showtime: ShowtimeDetail;
  server_time: string;
  rows: number;
  seats_per_row: number;
  seats: SeatStateItem[];
}

export interface Seat {
  seat_id: string;
  row: number;
  seat: number;
  tier: SeatTier;
  price: number;
}

export type HoldStatus = 'active' | 'paid' | 'released' | 'expired' | 'failed';

export interface Hold {
  id: string;
  showtime_id: number;
  status: HoldStatus;
  created_at: string;
  expires_at: string;
  total: number;
  seats: Seat[];
  booking_id: string | null;
}

export interface CreateHoldRequest {
  showtime_id: number;
  seat_ids: string[];
}

export interface Booking {
  id: string;
  ticket_code: string;
  status: 'confirmed';
  created_at: string;
  total: number;
  movie: { id: number; title: string; poster_url: string };
  showtime: { id: number; hall: string; starts_at: string };
  seats: Seat[];
}

// Detail payloads we read off the frozen error envelope.
export interface SeatTakenDetails {
  conflicting_seats?: string[];
  booking_id?: string;
  released_seats?: string[];
  hold_id?: string;
  retry_after_seconds?: number;
  field?: string;
}
