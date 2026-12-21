import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  AlertTriangle,
  Clock,
  Edit3,
  MapPin,
  PlusCircle,
  RefreshCw,
  Tractor,
  Trash2,
} from "lucide-react";
import { PortalShell } from "@/components/PortalNavbar";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingSkeleton } from "@/components/ui/LoadingSkeleton";
import { extractApiError, isRequestCancelled } from "@/services/httpClient";
import {
  deleteOwnerEquipment,
  fetchOwnerEquipment,
} from "@/services/ownerApi";
import { formatCurrencyINR } from "@/lib/utils";
import type { EquipmentListing } from "@/types/marketplace";

// Render the owner's equipment fleet management page.
export default function MyMachines() {
  const navigate = useNavigate();
  const [equipment, setEquipment] = useState<EquipmentListing[]>([]);
  const [loading, setLoading] = useState(true);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const abortControllerRef = useRef<AbortController | null>(null);

  // Load owner's listings from GET /api/v1/equipment/owner/me with AbortSignal support.
  const loadEquipment = useCallback(async () => {
    abortControllerRef.current?.abort();
    const controller = new AbortController();
    abortControllerRef.current = controller;

    setLoading(true);
    setError(null);
    try {
      const items = await fetchOwnerEquipment({
        page: 1,
        pageSize: 50,
        signal: controller.signal,
      });
      if (!controller.signal.aborted) {
        setEquipment(items);
      }
    } catch (err) {
      if (isRequestCancelled(err) || controller.signal.aborted) {
        return;
      }
      setError(extractApiError(err, "Unable to load your equipment fleet."));
    } finally {
      if (!controller.signal.aborted) {
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    loadEquipment();
    return () => {
      abortControllerRef.current?.abort();
    };
  }, [loadEquipment]);

  // Delete an owned equipment listing and refresh the list.
  const handleDelete = async (id: string) => {
    setDeletingId(id);
    setError(null);
    try {
      await deleteOwnerEquipment(id);
      setConfirmDeleteId(null);
      setEquipment((prev) => prev.filter((item) => item.id !== id));
    } catch (err) {
      setError(extractApiError(err, "Unable to delete equipment listing."));
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <PortalShell role="owner">
      <div className="space-y-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="font-display text-2xl font-extrabold text-agri-ink sm:text-3xl">
              My Equipment
            </h1>
            <p className="mt-1 text-sm text-agri-muted">
              Manage published machinery, rates, and availability schedules
            </p>
          </div>
          <Button size="sm" onClick={() => navigate("/add-machine")}>
            <PlusCircle className="h-4 w-4" />
            Add Equipment
          </Button>
        </div>

        {loading ? (
          <LoadingSkeleton count={3} variant="card" />
        ) : error ? (
          <div
            role="alert"
            className="flex flex-col items-center justify-center rounded-xl border border-[#a8322d]/30 bg-red-50/70 px-6 py-10 text-center"
          >
            <div className="mb-3 inline-flex h-11 w-11 items-center justify-center rounded-full bg-red-100 text-[#a8322d]">
              <AlertTriangle className="h-5 w-5" />
            </div>
            <h2 className="font-display text-lg font-bold text-agri-ink">
              Could not load your equipment
            </h2>
            <p className="mt-1.5 max-w-md text-sm text-[#a8322d]">{error}</p>
            <Button
              size="sm"
              variant="secondary"
              className="mt-5"
              onClick={loadEquipment}
            >
              <RefreshCw className="h-4 w-4" />
              Retry
            </Button>
          </div>
        ) : equipment.length === 0 ? (
          <div className="space-y-4">
            <EmptyState
              icon={<Tractor className="h-6 w-6" />}
              title="You haven't listed any equipment yet"
              description="Start listing your agricultural equipment to connect with farmers and earn from your machinery."
              actionLabel="Add Your First Equipment"
              onAction={() => navigate("/add-machine")}
            />
            <div className="rounded-lg border border-agri-border bg-white p-4 text-xs text-agri-muted">
              <p className="font-semibold text-agri-ink">
                Flexible Rental Models Supported
              </p>
              <p className="mt-1">
                Offer <strong>hourly rentals with a driver</strong> for quick
                field operations (ploughing, spraying, harvesting) or{" "}
                <strong>daily rentals without a driver</strong> for multi-day
                farm work—or enable both.
              </p>
            </div>
          </div>
        ) : (
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {equipment.map((item) => {
              const model = item.rentalModel ?? "DAILY";
              const showHourly =
                (model === "HOURLY" || model === "BOTH") &&
                (item.rentalPricePerHour ?? 0) > 0;
              const showDaily =
                model === "DAILY" ||
                model === "BOTH" ||
                (!showHourly && item.rentalPrice > 0);

              return (
                <article
                  key={item.id}
                  className="flex flex-col overflow-hidden rounded-xl border border-agri-border bg-white shadow-subtle"
                >
                  <div className="relative aspect-[16/10] bg-agri-ivory-muted">
                    {item.imageUrl ? (
                      <img
                        src={item.imageUrl}
                        alt={item.name}
                        className="h-full w-full object-cover"
                      />
                    ) : (
                      <div className="flex h-full items-center justify-center text-agri-muted/40">
                        <Tractor className="h-12 w-12" />
                      </div>
                    )}
                    <div className="absolute left-3 top-3 flex flex-wrap gap-1.5">
                      <Badge
                        variant={
                          item.status.toUpperCase() === "PUBLISHED"
                            ? "available"
                            : "neutral"
                        }
                      >
                        {item.status}
                      </Badge>
                      <Badge variant="neutral">
                        {model === "BOTH"
                          ? "Hourly & Daily"
                          : model === "HOURLY"
                            ? "Hourly"
                            : "Daily"}
                      </Badge>
                    </div>
                  </div>

                  <div className="flex flex-1 flex-col p-5">
                    <p className="text-xs font-semibold uppercase tracking-wider text-agri-secondary">
                      {item.categoryName}
                    </p>
                    <h2 className="mt-1 font-display text-lg font-bold text-agri-ink">
                      {item.name}
                    </h2>
                    <p className="mt-1 inline-flex items-center gap-1.5 text-xs text-agri-muted">
                      <MapPin className="h-3.5 w-3.5 text-agri-olive" />
                      {item.locationLabel}
                    </p>

                    <div className="mt-4 space-y-1.5 border-t border-agri-border pt-3">
                      {showHourly ? (
                        <div className="flex items-baseline justify-between">
                          <span className="inline-flex items-center gap-1 text-xs text-agri-muted">
                            <Clock className="h-3 w-3" />
                            Hourly rate
                          </span>
                          <span className="font-display text-base font-extrabold text-agri-forest">
                            {formatCurrencyINR(item.rentalPricePerHour ?? 0)}/hr
                          </span>
                        </div>
                      ) : null}
                      {showDaily ? (
                        <div className="flex items-baseline justify-between">
                          <span className="text-xs text-agri-muted">
                            Daily rate
                          </span>
                          <span className="font-display text-lg font-extrabold text-agri-forest">
                            {formatCurrencyINR(
                              item.rentalPricePerDay ?? item.rentalPrice
                            )}
                            /day
                          </span>
                        </div>
                      ) : null}
                    </div>

                    {confirmDeleteId === item.id ? (
                      <div className="mt-4 flex gap-2">
                        <Button
                          size="sm"
                          variant="secondary"
                          className="flex-1 text-[#a8322d]"
                          disabled={deletingId === item.id}
                          onClick={() => handleDelete(item.id)}
                        >
                          {deletingId === item.id ? "Deleting..." : "Confirm"}
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          className="flex-1"
                          onClick={() => setConfirmDeleteId(null)}
                        >
                          Cancel
                        </Button>
                      </div>
                    ) : (
                      <div className="mt-4 flex gap-2">
                        <Button
                          size="sm"
                          variant="secondary"
                          className="flex-1"
                          onClick={() => navigate(`/edit-machine/${item.id}`)}
                        >
                          <Edit3 className="h-3.5 w-3.5" />
                          Edit
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          className="text-[#a8322d] hover:bg-red-50"
                          onClick={() => setConfirmDeleteId(item.id)}
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </Button>
                      </div>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </div>
    </PortalShell>
  );
}
