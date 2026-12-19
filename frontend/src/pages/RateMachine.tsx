import React, { useEffect, useState } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { ArrowLeft, CheckCircle2, Star, Tractor } from "lucide-react";
import { PortalShell } from "@/components/PortalNavbar";
import { Button } from "@/components/ui/Button";
import { fetchBookings, submitReview } from "@/services/bookingsApi";
import { extractApiError } from "@/services/httpClient";
import { fetchEquipmentDetail } from "@/services/marketplaceApi";
import type { BookingRecord, EquipmentDetail } from "@/types/marketplace";

// Render the verified equipment review page tied to a completed booking.
export default function RateMachine() {
  const { machineId } = useParams<{ machineId: string }>();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const initialBookingId =
    searchParams.get("bookingId") || searchParams.get("rentalId") || "";

  const [equipment, setEquipment] = useState<EquipmentDetail | null>(null);
  const [completedBookings, setCompletedBookings] = useState<BookingRecord[]>(
    []
  );
  const [bookingId, setBookingId] = useState(initialBookingId);
  const [rating, setRating] = useState(0);
  const [reviewTitle, setReviewTitle] = useState("");
  const [reviewComment, setReviewComment] = useState("");
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!machineId) return;
    let active = true;
    setLoading(true);

    Promise.all([
      fetchEquipmentDetail(machineId),
      fetchBookings("farmer").catch(() => [] as BookingRecord[]),
    ])
      .then(([detail, bookings]) => {
        if (!active) return;
        setEquipment(detail);
        const matchingCompleted = bookings.filter(
          (b) =>
            b.status === "COMPLETED" &&
            String(b.equipmentId) === String(machineId)
        );
        setCompletedBookings(matchingCompleted);
        if (!initialBookingId && matchingCompleted[0]) {
          setBookingId(String(matchingCompleted[0].bookingId));
        }
      })
      .catch((err) => {
        if (active) {
          setError(extractApiError(err, "Unable to load equipment details."));
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [machineId, initialBookingId]);

  // Submit the verified booking review to POST /api/v1/reviews.
  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!rating) {
      setError("Please select a star rating from 1 to 5.");
      return;
    }
    if (!bookingId) {
      setError(
        "A completed booking is required to submit a verified review."
      );
      return;
    }

    setSubmitting(true);
    try {
      await submitReview({
        bookingId: Number(bookingId),
        equipmentId: Number(machineId),
        rating,
        reviewTitle: reviewTitle.trim() || undefined,
        reviewComment: reviewComment.trim() || undefined,
      });
      navigate("/my-rentals");
    } catch (err) {
      setError(extractApiError(err, "Unable to submit your review."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <PortalShell role="farmer">
      <div className="mx-auto max-w-2xl space-y-6">
        <button
          type="button"
          onClick={() => navigate(-1)}
          className="inline-flex items-center gap-2 rounded-md border border-agri-border bg-white px-3.5 py-2 text-sm font-medium text-agri-ink hover:bg-agri-ivory-muted"
        >
          <ArrowLeft className="h-4 w-4" />
          Back
        </button>

        <div className="rounded-xl border border-agri-border-strong bg-white p-6 shadow-card sm:p-8">
          <h1 className="font-display text-2xl font-extrabold text-agri-ink">
            Rate & Review Equipment
          </h1>
          <p className="mt-1 text-sm text-agri-muted">
            Share verified feedback from your completed rental
          </p>

          {loading ? (
            <p className="py-10 text-center text-sm text-agri-muted">
              Loading equipment details...
            </p>
          ) : (
            <form onSubmit={handleSubmit} className="mt-6 space-y-6">
              {equipment ? (
                <div className="flex items-center gap-4 rounded-lg border border-agri-border bg-agri-ivory p-4">
                  <div className="h-16 w-16 shrink-0 overflow-hidden rounded-md bg-white">
                    {equipment.imageUrl ? (
                      <img
                        src={equipment.imageUrl}
                        alt={equipment.name}
                        className="h-full w-full object-cover"
                      />
                    ) : (
                      <div className="flex h-full items-center justify-center text-agri-muted/40">
                        <Tractor className="h-7 w-7" />
                      </div>
                    )}
                  </div>
                  <div>
                    <h2 className="font-display text-lg font-bold text-agri-ink">
                      {equipment.name}
                    </h2>
                    <p className="text-xs text-agri-muted">
                      {equipment.categoryName} &bull; {equipment.locationLabel}
                    </p>
                  </div>
                </div>
              ) : null}

              {!initialBookingId && completedBookings.length > 0 ? (
                <div>
                  <label
                    htmlFor="rev-booking"
                    className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                  >
                    Completed Booking
                  </label>
                  <select
                    id="rev-booking"
                    value={bookingId}
                    onChange={(e) => setBookingId(e.target.value)}
                    className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                  >
                    {completedBookings.map((b) => (
                      <option key={b.bookingId} value={b.bookingId}>
                        {b.bookingNumber} (
                        {new Date(b.startAt).toLocaleDateString()})
                      </option>
                    ))}
                  </select>
                </div>
              ) : null}

              <div>
                <span className="mb-2 block text-xs font-semibold uppercase tracking-wider text-agri-secondary">
                  Overall Rating
                </span>
                <div className="flex gap-2">
                  {[1, 2, 3, 4, 5].map((starValue) => (
                    <button
                      key={starValue}
                      type="button"
                      onClick={() => setRating(starValue)}
                      aria-label={`Rate ${starValue} star${starValue > 1 ? "s" : ""}`}
                      className="rounded-md p-1 transition-transform hover:scale-110"
                    >
                      <Star
                        className={`h-8 w-8 ${
                          starValue <= rating
                            ? "fill-amber-400 text-amber-400"
                            : "text-gray-300"
                        }`}
                      />
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <label
                  htmlFor="rev-title"
                  className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                >
                  Review Headline (Optional)
                </label>
                <input
                  id="rev-title"
                  type="text"
                  value={reviewTitle}
                  onChange={(e) => setReviewTitle(e.target.value)}
                  placeholder="Reliable tractor and punctual delivery"
                  className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm focus:border-agri-forest focus:bg-white focus:outline-none"
                />
              </div>

              <div>
                <label
                  htmlFor="rev-comment"
                  className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                >
                  Your Experience
                </label>
                <textarea
                  id="rev-comment"
                  rows={4}
                  value={reviewComment}
                  onChange={(e) => setReviewComment(e.target.value)}
                  placeholder="Share how the equipment performed on your field..."
                  className="w-full rounded-md border border-agri-border bg-agri-ivory p-3 text-sm focus:border-agri-forest focus:bg-white focus:outline-none"
                />
              </div>

              {error ? (
                <div
                  role="alert"
                  className="rounded-md border border-[#a8322d]/30 bg-red-50 px-4 py-3 text-sm text-[#a8322d]"
                >
                  {error}
                </div>
              ) : null}

              <Button
                type="submit"
                size="lg"
                className="w-full"
                disabled={submitting || !rating}
              >
                <CheckCircle2 className="h-4 w-4" />
                {submitting ? "Submitting Review..." : "Submit Verified Review"}
              </Button>
            </form>
          )}
        </div>
      </div>
    </PortalShell>
  );
}
