import React, { useEffect, useState } from "react";
import { CheckCircle2, MapPin, Quote, Star } from "lucide-react";
import { SectionHeading } from "@/components/ui/SectionHeading";
import { LoadingSkeleton } from "@/components/ui/LoadingSkeleton";
import { fetchFeaturedReviews } from "@/services/marketplaceApi";
import type { FeaturedReview } from "@/types/marketplace";
import { useScrollReveal } from "@/hooks/useScrollReveal";

const PLATFORM_ADVANTAGES = [
  {
    eyebrow: "Operation-First Discovery",
    title: "Built for real crop cycles, not generic classifieds",
    detail:
      "Search by machine category, location, and exact rental dates—or describe your crop operation so AgriRent matches suitable categories.",
  },
  {
    eyebrow: "Owner-Defined Rates",
    title: "Clear itemized totals before you book",
    detail:
      "Every rental quote shows the owner's base rate, duration, security deposit, and applicable charges upfront before payment.",
  },
  {
    eyebrow: "Verified Community Feedback",
    title: "Reviews tied strictly to completed rentals",
    detail:
      "As farmers complete equipment bookings on AgriRent, verified rental reviews appear here directly from engagement records.",
  },
] as const;

// Render verified rental reviews and platform advantage highlights.
export const Testimonials: React.FC = () => {
  const { ref, isVisible } = useScrollReveal<HTMLElement>();
  const [reviews, setReviews] = useState<FeaturedReview[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    fetchFeaturedReviews().then((res) => {
      if (!active) return;
      setReviews(res.data);
      setLoading(false);
    });
    return () => {
      active = false;
    };
  }, []);

  return (
    <section
      id="testimonials"
      ref={ref}
      data-visible={isVisible}
      className="reveal-section border-y border-agri-border bg-agri-ivory py-16 lg:py-24"
    >
      <div className="agri-container">
        {loading ? (
          <div>
            <SectionHeading
              eyebrow="Community & Standards"
              title="Real Feedback From Completed Rentals."
            />
            <div className="mt-10">
              <LoadingSkeleton count={3} variant="category" />
            </div>
          </div>
        ) : reviews.length > 0 ? (
          <div>
            <SectionHeading
              eyebrow="Verified Reviews"
              title="Trusted Across Farming Operations."
              description="Feedback submitted by renters on completed AgriRent equipment bookings."
            />
            <div className="mt-10 grid grid-cols-1 gap-6 md:grid-cols-3">
              {reviews.slice(0, 3).map((review) => (
                <blockquote
                  key={review.reviewId}
                  className="flex flex-col justify-between rounded-xl border border-agri-border border-t-2 border-t-agri-forest bg-white p-7 shadow-subtle"
                >
                  <div>
                    <div className="flex items-center justify-between gap-3">
                      <Quote
                        className="h-6 w-6 text-agri-olive"
                        aria-hidden="true"
                      />
                      <span className="inline-flex items-center gap-1 text-xs font-semibold text-agri-ink">
                        <Star className="h-3.5 w-3.5 fill-amber-500 text-amber-500" />
                        {review.rating.toFixed(1)}
                      </span>
                    </div>
                    <p className="mt-5 font-display text-lg font-medium leading-relaxed text-agri-ink">
                      &ldquo;{review.comment}&rdquo;
                    </p>
                  </div>
                  <footer className="mt-6 border-t border-agri-border pt-4">
                    <p className="text-sm font-bold text-agri-ink">
                      {review.reviewerName}
                    </p>
                    <p className="mt-0.5 flex items-center gap-1.5 text-xs text-agri-muted">
                      <MapPin className="h-3 w-3" aria-hidden="true" />
                      <span>{review.locationLabel}</span>
                    </p>
                  </footer>
                </blockquote>
              ))}
            </div>
          </div>
        ) : (
          <div>
            <SectionHeading
              eyebrow="Platform Standards"
              title="Designed for Dependable Agricultural Rentals."
              description="Verified customer reviews appear here automatically once completed bookings receive feedback. Meanwhile, every listing follows clear platform standards."
            />
            <div className="mt-10 grid grid-cols-1 gap-6 md:grid-cols-3">
              {PLATFORM_ADVANTAGES.map((item) => (
                <article
                  key={item.title}
                  className="flex flex-col justify-between rounded-xl border border-agri-border border-l-4 border-l-agri-forest bg-white p-7 shadow-subtle"
                >
                  <div>
                    <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-agri-secondary">
                      {item.eyebrow}
                    </p>
                    <h3 className="mt-3 font-display text-xl font-bold leading-snug text-agri-ink">
                      {item.title}
                    </h3>
                    <p className="mt-3 text-sm leading-relaxed text-agri-muted sm:text-base">
                      {item.detail}
                    </p>
                  </div>
                  <div className="mt-6 flex items-center gap-2 border-t border-agri-border pt-4 text-xs font-semibold text-agri-forest">
                    <CheckCircle2 className="h-4 w-4 text-agri-olive" aria-hidden="true" />
                    <span>Built into every booking workflow</span>
                  </div>
                </article>
              ))}
            </div>
          </div>
        )}
      </div>
    </section>
  );
};
