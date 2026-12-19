import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Edit3,
  MapPin,
  PlusCircle,
  Tractor,
  Trash2,
} from "lucide-react";
import { PortalShell } from "@/components/PortalNavbar";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { extractApiError } from "@/services/httpClient";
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

  // Load owner's listings from GET /api/v1/equipment/owner/me.
  const loadEquipment = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const items = await fetchOwnerEquipment();
      setEquipment(items);
    } catch (err) {
      setError(extractApiError(err, "Unable to load your equipment fleet."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadEquipment();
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

        {error ? (
          <div
            role="alert"
            className="rounded-md border border-[#a8322d]/30 bg-red-50 px-4 py-3 text-sm text-[#a8322d]"
          >
            {error}
          </div>
        ) : null}

        {loading ? (
          <div className="rounded-xl border border-agri-border bg-white p-10 text-center text-sm text-agri-muted">
            Loading your machinery listings...
          </div>
        ) : equipment.length === 0 ? (
          <EmptyState
            icon={<Tractor className="h-6 w-6" />}
            title="No equipment listed yet"
            description="Add your first tractor, harvester, sprayer, or implement to start receiving farmer bookings."
            actionLabel="Add Equipment"
            onAction={() => navigate("/add-machine")}
          />
        ) : (
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {equipment.map((item) => (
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
                  <div className="absolute left-3 top-3">
                    <Badge
                      variant={
                        item.status.toUpperCase() === "PUBLISHED"
                          ? "available"
                          : "neutral"
                      }
                    >
                      {item.status}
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

                  <div className="mt-4 flex items-baseline justify-between border-t border-agri-border pt-3">
                    <span className="text-xs text-agri-muted">Daily rate</span>
                    <span className="font-display text-lg font-extrabold text-agri-forest">
                      {formatCurrencyINR(item.rentalPrice)}/day
                    </span>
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
            ))}
          </div>
        )}
      </div>
    </PortalShell>
  );
}
