import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft,
  CalendarCheck,
  CheckCircle2,
  MapPin,
  ShieldCheck,
  Star,
  Tractor,
  User,
} from "lucide-react";
import { Navbar } from "@/components/landing/Navbar";
import { Footer } from "@/components/landing/Footer";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import {
  fetchEquipmentAvailability,
  fetchEquipmentDetail,
} from "@/services/marketplaceApi";
import { extractApiError } from "@/services/httpClient";
import { formatCurrencyINR } from "@/lib/utils";
import type { AvailabilityBlock, EquipmentDetail } from "@/types/marketplace";

// Render the equipment detail page with gallery, specs, availability blocks, and booking CTA.
export default function ViewMachine() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();

  const [equipment, setEquipment] = useState<EquipmentDetail | null>(null);
  const [blocks, setBlocks] = useState<AvailabilityBlock[]>([]);
  const [selectedImage, setSelectedImage] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) {
      setError("Equipment ID is missing.");
      setLoading(false);
      return;
    }

    let active = true;
    setLoading(true);
    setError(null);

    Promise.all([
      fetchEquipmentDetail(id),
      fetchEquipmentAvailability(id).catch(() => [] as AvailabilityBlock[]),
    ])
      .then(([detail, availability]) => {
        if (!active) return;
        setEquipment(detail);
        setBlocks(availability);
        const primary =
          detail.images.find((img) => img.isPrimary)?.imageUrl ||
          detail.images[0]?.imageUrl ||
          detail.imageUrl ||
          null;
        setSelectedImage(primary);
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
  }, [id]);

  return (
    <div className="min-h-screen bg-agri-ivory text-agri-ink">
      <Navbar />
      <main className="agri-container py-8 lg:py-12">
        <button
          type="button"
          onClick={() => navigate(-1)}
          className="mb-6 inline-flex items-center gap-2 rounded-md border border-agri-border bg-white px-3.5 py-2 text-sm font-medium text-agri-ink transition-colors hover:bg-agri-ivory-muted"
        >
          <ArrowLeft className="h-4 w-4" />
          Back
        </button>

        {loading ? (
          <div className="rounded-xl border border-agri-border bg-white p-12 text-center text-sm text-agri-muted">
            Loading equipment specifications...
          </div>
        ) : error || !equipment ? (
          <EmptyState
            icon={<Tractor className="h-6 w-6" />}
            title="Equipment unavailable"
            description={error || "This listing could not be found."}
            actionLabel="Browse Marketplace"
            onAction={() => navigate("/equipment")}
          />
        ) : (
          <div className="grid gap-8 lg:grid-cols-12">
            {/* Left Column: Gallery & Details */}
            <div className="space-y-6 lg:col-span-8">
              <div className="overflow-hidden rounded-xl border border-agri-border-strong bg-white shadow-card">
                <div className="aspect-[16/10] w-full bg-agri-ivory-muted">
                  {selectedImage ? (
                    <img
                      src={selectedImage}
                      alt={equipment.name}
                      className="h-full w-full object-cover"
                    />
                  ) : (
                    <div className="flex h-full items-center justify-center text-agri-muted/40">
                      <Tractor className="h-20 w-20" />
                    </div>
                  )}
                </div>

                {equipment.images.length > 1 ? (
                  <div className="flex gap-2 overflow-x-auto border-t border-agri-border p-3">
                    {equipment.images.map((img) => (
                      <button
                        key={img.equipmentImageId}
                        type="button"
                        onClick={() => setSelectedImage(img.imageUrl)}
                        className={`h-16 w-24 shrink-0 overflow-hidden rounded-md border-2 transition-all ${
                          selectedImage === img.imageUrl
                            ? "border-agri-forest"
                            : "border-transparent opacity-75 hover:opacity-100"
                        }`}
                      >
                        <img
                          src={img.imageUrl}
                          alt={img.altText || equipment.name}
                          className="h-full w-full object-cover"
                        />
                      </button>
                    ))}
                  </div>
                ) : null}

                <div className="p-6 sm:p-8">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="neutral">{equipment.categoryName}</Badge>
                    <Badge
                      variant={equipment.isAvailable ? "available" : "unavailable"}
                    >
                      {equipment.isAvailable ? "Available" : equipment.status}
                    </Badge>
                    {equipment.condition ? (
                      <Badge variant="neutral">{equipment.condition}</Badge>
                    ) : null}
                  </div>

                  <h1 className="mt-3 font-display text-2xl font-extrabold text-agri-ink sm:text-3xl">
                    {equipment.name}
                  </h1>

                  <div className="mt-3 flex flex-wrap items-center gap-4 text-sm text-agri-muted">
                    <span className="inline-flex items-center gap-1.5">
                      <MapPin className="h-4 w-4 text-agri-olive" />
                      {equipment.locationLabel}
                    </span>
                    {equipment.averageRating ? (
                      <span className="inline-flex items-center gap-1 font-medium text-agri-ink">
                        <Star className="h-4 w-4 fill-amber-400 text-amber-400" />
                        {equipment.averageRating.toFixed(1)} (
                        {equipment.reviewCount ?? 0} reviews)
                      </span>
                    ) : null}
                  </div>

                  <div className="mt-6 grid gap-4 border-y border-agri-border py-5 sm:grid-cols-3">
                    <div>
                      <p className="text-xs font-semibold uppercase tracking-wider text-agri-muted">
                        Brand / Model
                      </p>
                      <p className="mt-1 text-sm font-semibold text-agri-ink">
                        {[equipment.brand, equipment.model]
                          .filter(Boolean)
                          .join(" ") || "Standard"}
                      </p>
                    </div>
                    <div>
                      <p className="text-xs font-semibold uppercase tracking-wider text-agri-muted">
                        Manufacturing Year
                      </p>
                      <p className="mt-1 text-sm font-semibold text-agri-ink">
                        {equipment.manufacturingYear ?? "Not specified"}
                      </p>
                    </div>
                    <div>
                      <p className="text-xs font-semibold uppercase tracking-wider text-agri-muted">
                        Rental Window
                      </p>
                      <p className="mt-1 text-sm font-semibold text-agri-ink">
                        Min {equipment.minimumRentalDays ?? 1} day(s)
                        {equipment.maximumRentalDays
                          ? ` • Max ${equipment.maximumRentalDays} days`
                          : ""}
                      </p>
                    </div>
                  </div>

                  <div className="mt-6">
                    <h2 className="font-display text-lg font-bold text-agri-ink">
                      Description & Specifications
                    </h2>
                    <p className="mt-2 whitespace-pre-line text-sm leading-relaxed text-agri-muted">
                      {equipment.description ||
                        "Well-maintained agricultural equipment ready for seasonal field operations."}
                    </p>
                  </div>
                </div>
              </div>
            </div>

            {/* Right Column: Pricing, Owner & Availability */}
            <div className="space-y-6 lg:col-span-4">
              <div className="rounded-xl border border-agri-border-strong bg-white p-6 shadow-card">
                <p className="text-xs font-semibold uppercase tracking-wider text-agri-secondary">
                  Owner-Listed Rate
                </p>
                <div className="mt-2 flex items-baseline gap-1.5">
                  <span className="font-display text-3xl font-extrabold text-agri-forest">
                    {formatCurrencyINR(equipment.rentalPrice)}
                  </span>
                  <span className="text-sm text-agri-muted">/ day</span>
                </div>

                {equipment.securityDeposit !== undefined &&
                equipment.securityDeposit > 0 ? (
                  <p className="mt-2 text-xs text-agri-muted">
                    Refundable security deposit:{" "}
                    <span className="font-semibold text-agri-ink">
                      {formatCurrencyINR(equipment.securityDeposit)}
                    </span>
                  </p>
                ) : null}

                <div className="mt-6 space-y-3">
                  <Button
                    size="lg"
                    className="w-full"
                    disabled={!equipment.isAvailable}
                    onClick={() => navigate(`/rent-machine/${equipment.id}`)}
                  >
                    <CalendarCheck className="h-4 w-4" />
                    {equipment.isAvailable
                      ? "Check Dates & Book"
                      : "Currently Unavailable"}
                  </Button>
                </div>

                <div className="mt-6 border-t border-agri-border pt-5">
                  <p className="text-xs font-semibold uppercase tracking-wider text-agri-muted">
                    Equipment Owner
                  </p>
                  <div className="mt-3 flex items-center gap-3">
                    <div className="flex h-10 w-10 items-center justify-center rounded-full bg-agri-ivory text-agri-forest">
                      <User className="h-5 w-5" />
                    </div>
                    <div>
                      <p className="font-semibold text-agri-ink">
                        {equipment.ownerName}
                      </p>
                      <p className="inline-flex items-center gap-1 text-xs text-agri-secondary">
                        {equipment.ownerVerified ? (
                          <>
                            <ShieldCheck className="h-3.5 w-3.5" />
                            Verified Owner
                          </>
                        ) : (
                          <>
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            Registered Owner
                          </>
                        )}
                      </p>
                    </div>
                  </div>
                </div>
              </div>

              <div className="rounded-xl border border-agri-border bg-white p-5 shadow-subtle">
                <h3 className="font-display text-sm font-bold text-agri-ink">
                  Upcoming Reserved Dates
                </h3>
                {blocks.length === 0 ? (
                  <p className="mt-2 text-xs text-agri-muted">
                    No blocked dates on record. All upcoming dates are open for
                    booking.
                  </p>
                ) : (
                  <ul className="mt-3 space-y-2">
                    {blocks.slice(0, 6).map((b) => (
                      <li
                        key={b.availabilityBlockId}
                        className="flex items-center justify-between rounded-md bg-agri-ivory px-3 py-2 text-xs"
                      >
                        <span className="font-medium text-agri-ink">
                          {new Date(b.startAt).toLocaleDateString()} &ndash;{" "}
                          {new Date(b.endAt).toLocaleDateString()}
                        </span>
                        <Badge variant="unavailable">{b.blockType}</Badge>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          </div>
        )}
      </main>
      <Footer />
    </div>
  );
}
