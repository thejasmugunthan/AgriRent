import React, { useCallback, useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft,
  CalendarOff,
  Camera,
  Save,
  Trash2,
} from "lucide-react";
import { PortalShell } from "@/components/PortalNavbar";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { fetchMyAddresses, uploadFile } from "@/services/authApi";
import { extractApiError } from "@/services/httpClient";
import {
  fetchCategories,
  fetchEquipmentAvailability,
  fetchEquipmentDetail,
} from "@/services/marketplaceApi";
import {
  addEquipmentImage,
  createAvailabilityBlock,
  deleteAvailabilityBlock,
  updateOwnerEquipment,
} from "@/services/ownerApi";
import type {
  AvailabilityBlock,
  EquipmentCategory,
  UserAddress,
} from "@/types/marketplace";

// Render the owner equipment editor and availability block manager.
export default function EditMachine() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();

  const [categories, setCategories] = useState<EquipmentCategory[]>([]);
  const [addresses, setAddresses] = useState<UserAddress[]>([]);
  const [blocks, setBlocks] = useState<AvailabilityBlock[]>([]);

  const [equipmentName, setEquipmentName] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [addressId, setAddressId] = useState("");
  const [brand, setBrand] = useState("");
  const [model, setModel] = useState("");
  const [manufacturingYear, setManufacturingYear] = useState("");
  const [condition, setCondition] = useState("GOOD");
  const [rentalPricePerDay, setRentalPricePerDay] = useState("");
  const [securityDeposit, setSecurityDeposit] = useState("0");
  const [minimumRentalDays, setMinimumRentalDays] = useState("1");
  const [maximumRentalDays, setMaximumRentalDays] = useState("");
  const [status, setStatus] = useState<"PUBLISHED" | "DRAFT" | "UNAVAILABLE">(
    "PUBLISHED"
  );
  const [description, setDescription] = useState("");
  const [rowVersion, setRowVersion] = useState<string | null>(null);

  const [imageFile, setImageFile] = useState<File | null>(null);
  const [imagePreview, setImagePreview] = useState<string | null>(null);

  const [blockStart, setBlockStart] = useState("");
  const [blockEnd, setBlockEnd] = useState("");
  const [blockReason, setBlockReason] = useState("Scheduled maintenance");

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Load equipment record, categories, addresses, and availability blocks.
  const loadData = useCallback(async () => {
    if (!id) return;
    setLoading(true);
    setError(null);
    try {
      const [detail, catRes, addrList, avail] = await Promise.all([
        fetchEquipmentDetail(id),
        fetchCategories(),
        fetchMyAddresses().catch(() => [] as UserAddress[]),
        fetchEquipmentAvailability(id).catch(() => [] as AvailabilityBlock[]),
      ]);
      setCategories(catRes.data);
      setAddresses(addrList);
      setBlocks(avail);

      setEquipmentName(detail.name);
      setCategoryId(String(detail.categoryId ?? ""));
      setAddressId(String(detail.addressId ?? addrList[0]?.addressId ?? ""));
      setBrand(detail.brand ?? "");
      setModel(detail.model ?? "");
      setManufacturingYear(
        detail.manufacturingYear ? String(detail.manufacturingYear) : ""
      );
      setCondition(detail.condition ?? "GOOD");
      setRentalPricePerDay(String(detail.rentalPrice));
      setSecurityDeposit(String(detail.securityDeposit ?? 0));
      setMinimumRentalDays(String(detail.minimumRentalDays ?? 1));
      setMaximumRentalDays(
        detail.maximumRentalDays ? String(detail.maximumRentalDays) : ""
      );
      const upperStatus = detail.status.toUpperCase();
      setStatus(
        upperStatus === "DRAFT" || upperStatus === "UNAVAILABLE"
          ? upperStatus
          : "PUBLISHED"
      );
      setDescription(detail.description);
      setRowVersion(detail.rowVersion ?? null);
      setImagePreview(detail.images[0]?.imageUrl || detail.imageUrl || null);
    } catch (err) {
      setError(extractApiError(err, "Unable to load equipment details."));
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  // Persist updated equipment details and upload any new primary image.
  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!id) return;
    setSaving(true);
    setError(null);
    setNotice(null);

    try {
      await updateOwnerEquipment(id, {
        categoryId: categoryId ? Number(categoryId) : undefined,
        addressId: addressId ? Number(addressId) : undefined,
        equipmentName: equipmentName.trim(),
        description: description.trim(),
        brand: brand.trim() || undefined,
        model: model.trim() || undefined,
        manufacturingYear: manufacturingYear
          ? Number(manufacturingYear)
          : undefined,
        condition,
        rentalPricePerDay: Number(rentalPricePerDay),
        securityDeposit: Number(securityDeposit || 0),
        minimumRentalDays: Number(minimumRentalDays || 1),
        maximumRentalDays: maximumRentalDays
          ? Number(maximumRentalDays)
          : null,
        status,
        rowVersion,
      });

      if (imageFile) {
        const uploaded = await uploadFile(imageFile);
        await addEquipmentImage(id, {
          imageUrl: uploaded.url,
          storageKey: uploaded.storageKey,
          altText: equipmentName.trim(),
          isPrimary: true,
        });
      }

      navigate("/my-machines");
    } catch (err) {
      setError(extractApiError(err, "Failed to update equipment."));
    } finally {
      setSaving(false);
    }
  };

  // Add a maintenance or personal availability block to the equipment calendar.
  const handleAddBlock = async () => {
    if (!id || !blockStart || !blockEnd) {
      setError("Select start and end dates for the availability block.");
      return;
    }
    setError(null);
    try {
      const created = await createAvailabilityBlock(id, {
        startAt: `${blockStart}T00:00:00Z`,
        endAt: `${blockEnd}T23:59:59Z`,
        blockType: "MAINTENANCE",
        reason: blockReason.trim() || undefined,
      });
      setBlocks((prev) => [...prev, created]);
      setBlockStart("");
      setBlockEnd("");
      setNotice("Availability block added.");
    } catch (err) {
      setError(extractApiError(err, "Unable to create availability block."));
    }
  };

  // Remove an existing availability block by ID.
  const handleRemoveBlock = async (blockId: number) => {
    if (!id) return;
    try {
      await deleteAvailabilityBlock(id, blockId);
      setBlocks((prev) => prev.filter((b) => b.availabilityBlockId !== blockId));
    } catch (err) {
      setError(extractApiError(err, "Unable to remove availability block."));
    }
  };

  return (
    <PortalShell role="owner">
      <div className="mx-auto max-w-3xl space-y-6">
        <button
          type="button"
          onClick={() => navigate("/my-machines")}
          className="inline-flex items-center gap-2 rounded-md border border-agri-border bg-white px-3.5 py-2 text-sm font-medium text-agri-ink hover:bg-agri-ivory-muted"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to My Equipment
        </button>

        {loading ? (
          <div className="rounded-xl border border-agri-border bg-white p-10 text-center text-sm text-agri-muted">
            Loading equipment record...
          </div>
        ) : (
          <>
            <form
              onSubmit={handleSave}
              className="space-y-6 rounded-xl border border-agri-border-strong bg-white p-6 shadow-card sm:p-8"
            >
              <div>
                <h1 className="font-display text-2xl font-extrabold text-agri-ink">
                  Edit Equipment
                </h1>
                <p className="mt-1 text-sm text-agri-muted">
                  Update rates, specifications, and publication status
                </p>
              </div>

              {error ? (
                <div
                  role="alert"
                  className="rounded-md border border-[#a8322d]/30 bg-red-50 px-4 py-3 text-sm text-[#a8322d]"
                >
                  {error}
                </div>
              ) : null}

              {notice ? (
                <div className="rounded-md border border-agri-forest/30 bg-agri-ivory px-4 py-3 text-sm text-agri-forest">
                  {notice}
                </div>
              ) : null}

              <div className="grid gap-4 sm:grid-cols-2">
                <div className="sm:col-span-2">
                  <label
                    htmlFor="edit-name"
                    className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                  >
                    Equipment Name
                  </label>
                  <input
                    id="edit-name"
                    required
                    value={equipmentName}
                    onChange={(e) => setEquipmentName(e.target.value)}
                    className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                  />
                </div>

                <div>
                  <label
                    htmlFor="edit-cat"
                    className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                  >
                    Category
                  </label>
                  <select
                    id="edit-cat"
                    value={categoryId}
                    onChange={(e) => setCategoryId(e.target.value)}
                    className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                  >
                    {categories.map((c) => (
                      <option key={c.categoryId} value={c.categoryId}>
                        {c.categoryName}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label
                    htmlFor="edit-status"
                    className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                  >
                    Status
                  </label>
                  <select
                    id="edit-status"
                    value={status}
                    onChange={(e) =>
                      setStatus(
                        e.target.value as "PUBLISHED" | "DRAFT" | "UNAVAILABLE"
                      )
                    }
                    className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                  >
                    <option value="PUBLISHED">Published</option>
                    <option value="UNAVAILABLE">Unavailable</option>
                    <option value="DRAFT">Draft</option>
                  </select>
                </div>

                <div>
                  <label
                    htmlFor="edit-rate"
                    className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                  >
                    Daily Rental Price (INR)
                  </label>
                  <input
                    id="edit-rate"
                    type="number"
                    min={1}
                    step="0.01"
                    required
                    value={rentalPricePerDay}
                    onChange={(e) => setRentalPricePerDay(e.target.value)}
                    className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                  />
                </div>

                <div>
                  <label
                    htmlFor="edit-deposit"
                    className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                  >
                    Security Deposit (INR)
                  </label>
                  <input
                    id="edit-deposit"
                    type="number"
                    min={0}
                    step="0.01"
                    value={securityDeposit}
                    onChange={(e) => setSecurityDeposit(e.target.value)}
                    className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                  />
                </div>

                <div>
                  <label
                    htmlFor="edit-brand"
                    className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                  >
                    Brand
                  </label>
                  <input
                    id="edit-brand"
                    value={brand}
                    onChange={(e) => setBrand(e.target.value)}
                    className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                  />
                </div>

                <div>
                  <label
                    htmlFor="edit-model"
                    className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                  >
                    Model
                  </label>
                  <input
                    id="edit-model"
                    value={model}
                    onChange={(e) => setModel(e.target.value)}
                    className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                  />
                </div>

                {addresses.length > 0 ? (
                  <div className="sm:col-span-2">
                    <label
                      htmlFor="edit-address"
                      className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                    >
                      Pickup Address
                    </label>
                    <select
                      id="edit-address"
                      value={addressId}
                      onChange={(e) => setAddressId(e.target.value)}
                      className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                    >
                      {addresses.map((a) => (
                        <option key={a.addressId} value={a.addressId}>
                          {a.addressLine1} ({a.postalCode})
                        </option>
                      ))}
                    </select>
                  </div>
                ) : null}

                <div className="sm:col-span-2">
                  <label
                    htmlFor="edit-desc"
                    className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                  >
                    Description
                  </label>
                  <textarea
                    id="edit-desc"
                    rows={3}
                    value={description}
                    onChange={(e) => setDescription(e.target.value)}
                    className="w-full rounded-md border border-agri-border bg-agri-ivory p-3 text-sm"
                  />
                </div>
              </div>

              <div>
                <label className="flex cursor-pointer items-center justify-center gap-2 rounded-lg border border-dashed border-agri-border-strong bg-agri-ivory p-4 text-sm font-medium text-agri-ink hover:border-agri-forest">
                  <Camera className="h-4 w-4 text-agri-forest" />
                  <span>
                    {imageFile ? imageFile.name : "Upload additional image"}
                  </span>
                  <input
                    type="file"
                    accept="image/*"
                    className="hidden"
                    onChange={(e) => {
                      const f = e.target.files?.[0];
                      if (f) {
                        setImageFile(f);
                        setImagePreview(URL.createObjectURL(f));
                      }
                    }}
                  />
                </label>
                {imagePreview ? (
                  <img
                    src={imagePreview}
                    alt="Equipment preview"
                    className="mt-3 h-40 w-full rounded-lg object-cover"
                  />
                ) : null}
              </div>

              <Button type="submit" size="lg" className="w-full" disabled={saving}>
                <Save className="h-4 w-4" />
                {saving ? "Updating Equipment..." : "Save Changes"}
              </Button>
            </form>

            {/* Availability Blocks Manager */}
            <section className="rounded-xl border border-agri-border bg-white p-6 shadow-subtle">
              <h2 className="flex items-center gap-2 font-display text-lg font-bold text-agri-ink">
                <CalendarOff className="h-5 w-5 text-agri-secondary" />
                Maintenance & Availability Blocks
              </h2>
              <p className="mt-1 text-xs text-agri-muted">
                Block dates when the machine is undergoing maintenance or
                unavailable for rent.
              </p>

              <div className="mt-4 grid gap-3 sm:grid-cols-4">
                <input
                  type="date"
                  value={blockStart}
                  onChange={(e) => setBlockStart(e.target.value)}
                  className="h-10 rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                />
                <input
                  type="date"
                  value={blockEnd}
                  onChange={(e) => setBlockEnd(e.target.value)}
                  className="h-10 rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                />
                <input
                  type="text"
                  value={blockReason}
                  onChange={(e) => setBlockReason(e.target.value)}
                  placeholder="Reason"
                  className="h-10 rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                />
                <Button type="button" size="sm" onClick={handleAddBlock}>
                  Block Dates
                </Button>
              </div>

              {blocks.length > 0 ? (
                <ul className="mt-4 space-y-2">
                  {blocks.map((b) => (
                    <li
                      key={b.availabilityBlockId}
                      className="flex items-center justify-between rounded-md bg-agri-ivory px-3.5 py-2.5 text-xs"
                    >
                      <div>
                        <span className="font-semibold text-agri-ink">
                          {new Date(b.startAt).toLocaleDateString()} &ndash;{" "}
                          {new Date(b.endAt).toLocaleDateString()}
                        </span>
                        {b.reason ? (
                          <span className="ml-2 text-agri-muted">
                            ({b.reason})
                          </span>
                        ) : null}
                      </div>
                      <div className="flex items-center gap-2">
                        <Badge variant="neutral">{b.blockType}</Badge>
                        {b.blockType !== "BOOKED" ? (
                          <button
                            type="button"
                            onClick={() =>
                              handleRemoveBlock(b.availabilityBlockId)
                            }
                            aria-label="Remove block"
                            className="rounded p-1 text-[#a8322d] hover:bg-red-50"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        ) : null}
                      </div>
                    </li>
                  ))}
                </ul>
              ) : null}
            </section>
          </>
        )}
      </div>
    </PortalShell>
  );
}
