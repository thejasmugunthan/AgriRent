import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  ArrowLeft,
  Calculator,
  Camera,
  MapPin,
  Plus,
  Save,
} from "lucide-react";
import { PortalShell } from "@/components/PortalNavbar";
import { Button } from "@/components/ui/Button";
import {
  createMyAddress,
  fetchDistricts,
  fetchMyAddresses,
  fetchStates,
  uploadFile,
} from "@/services/authApi";
import { extractApiError } from "@/services/httpClient";
import { estimatePricing, fetchCategories } from "@/services/marketplaceApi";
import {
  addEquipmentImage,
  createOwnerEquipment,
} from "@/services/ownerApi";
import { formatCurrencyINR } from "@/lib/utils";
import type {
  DistrictOption,
  EquipmentCategory,
  PricingBreakdown,
  StateOption,
  UserAddress,
} from "@/types/marketplace";

// Render the equipment creation workflow wired to FastAPI /api/v1/equipment and /api/v1/uploads/files.
export default function AddMachine() {
  const navigate = useNavigate();

  const [categories, setCategories] = useState<EquipmentCategory[]>([]);
  const [addresses, setAddresses] = useState<UserAddress[]>([]);
  const [states, setStates] = useState<StateOption[]>([]);
  const [districts, setDistricts] = useState<DistrictOption[]>([]);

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
  const [status, setStatus] = useState<"PUBLISHED" | "DRAFT">("PUBLISHED");
  const [description, setDescription] = useState("");

  const [imageFile, setImageFile] = useState<File | null>(null);
  const [imagePreview, setImagePreview] = useState<string | null>(null);
  const [pricingPreview, setPricingPreview] = useState<PricingBreakdown | null>(
    null
  );

  const [showNewAddress, setShowNewAddress] = useState(false);
  const [addrStateId, setAddrStateId] = useState("");
  const [addrDistrictId, setAddrDistrictId] = useState("");
  const [addrLine1, setAddrLine1] = useState("");
  const [addrPostalCode, setAddrPostalCode] = useState("");

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      fetchCategories(),
      fetchMyAddresses().catch(() => [] as UserAddress[]),
      fetchStates().catch(() => [] as StateOption[]),
    ]).then(([catRes, addrList, stateList]) => {
      setCategories(catRes.data);
      setAddresses(addrList);
      setStates(stateList);
      if (catRes.data[0]) setCategoryId(String(catRes.data[0].categoryId));
      const def = addrList.find((a) => a.isDefault) || addrList[0];
      if (def) setAddressId(String(def.addressId));
      else if (addrList.length === 0) setShowNewAddress(true);
    });
  }, []);

  useEffect(() => {
    if (!addrStateId) {
      setDistricts([]);
      return;
    }
    fetchDistricts(Number(addrStateId))
      .then((list) => {
        setDistricts(list);
        if (list[0]) setAddrDistrictId(String(list[0].districtId));
      })
      .catch(() => setDistricts([]));
  }, [addrStateId]);

  // Save a quick equipment depot address when owner has no addresses yet.
  const handleCreateAddress = async () => {
    if (!addrDistrictId || !addrLine1.trim() || !addrPostalCode.trim()) {
      setError("Please fill state, district, street address, and pincode.");
      return;
    }
    setError(null);
    try {
      const created = await createMyAddress({
        addressType: "BUSINESS",
        addressLine1: addrLine1.trim(),
        districtId: Number(addrDistrictId),
        postalCode: addrPostalCode.trim(),
        isDefault: addresses.length === 0,
      });
      setAddresses((prev) => [...prev, created]);
      setAddressId(String(created.addressId));
      setShowNewAddress(false);
      setAddrLine1("");
      setAddrPostalCode("");
    } catch (err) {
      setError(extractApiError(err, "Unable to save equipment address."));
    }
  };

  // Preview deterministic pricing breakdown for a sample 3-day booking.
  const handlePreviewPricing = async () => {
    const rate = Number(rentalPricePerDay);
    if (!rate || rate <= 0) {
      setError("Enter a valid daily rental rate to preview pricing.");
      return;
    }
    setError(null);
    try {
      const breakdown = await estimatePricing({
        rentalPricePerDay: rate,
        securityDeposit: Number(securityDeposit || 0),
        rentalDays: 3,
        includeTax: true,
      });
      setPricingPreview(breakdown);
    } catch (err) {
      setError(extractApiError(err, "Unable to calculate pricing preview."));
    }
  };

  // Create the equipment record and upload any selected image file.
  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    if (!equipmentName.trim() || !categoryId || !addressId) {
      setError("Equipment name, category, and pickup address are required.");
      return;
    }
    if (!rentalPricePerDay || Number(rentalPricePerDay) <= 0) {
      setError("Daily rental price must be greater than zero.");
      return;
    }

    setLoading(true);
    try {
      const created = await createOwnerEquipment({
        categoryId: Number(categoryId),
        addressId: Number(addressId),
        equipmentName: equipmentName.trim(),
        description:
          description.trim() ||
          `${equipmentName.trim()} available for seasonal agricultural rental.`,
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
          : undefined,
        status,
      });

      if (imageFile && created.id) {
        const uploaded = await uploadFile(imageFile);
        await addEquipmentImage(created.id, {
          imageUrl: uploaded.url,
          storageKey: uploaded.storageKey,
          altText: equipmentName.trim(),
          displayOrder: 0,
          isPrimary: true,
        });
      }

      navigate("/my-machines");
    } catch (err) {
      setError(extractApiError(err, "Unable to save equipment listing."));
    } finally {
      setLoading(false);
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

        <form
          onSubmit={handleSubmit}
          className="space-y-6 rounded-xl border border-agri-border-strong bg-white p-6 shadow-card sm:p-8"
        >
          <div>
            <h1 className="font-display text-2xl font-extrabold text-agri-ink">
              List Agricultural Equipment
            </h1>
            <p className="mt-1 text-sm text-agri-muted">
              Set transparent daily rates and availability for nearby farmers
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

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <label
                htmlFor="eq-name"
                className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
              >
                Equipment Name
              </label>
              <input
                id="eq-name"
                required
                value={equipmentName}
                onChange={(e) => setEquipmentName(e.target.value)}
                placeholder="John Deere 5050D 50HP Tractor"
                className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
              />
            </div>

            <div>
              <label
                htmlFor="eq-cat"
                className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
              >
                Category
              </label>
              <select
                id="eq-cat"
                required
                value={categoryId}
                onChange={(e) => setCategoryId(e.target.value)}
                className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
              >
                <option value="">Select category</option>
                {categories.map((c) => (
                  <option key={c.categoryId} value={c.categoryId}>
                    {c.categoryName}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label
                htmlFor="eq-condition"
                className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
              >
                Condition
              </label>
              <select
                id="eq-condition"
                value={condition}
                onChange={(e) => setCondition(e.target.value)}
                className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
              >
                <option value="EXCELLENT">Excellent</option>
                <option value="GOOD">Good</option>
                <option value="FAIR">Fair</option>
              </select>
            </div>

            <div>
              <label
                htmlFor="eq-brand"
                className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
              >
                Brand
              </label>
              <input
                id="eq-brand"
                value={brand}
                onChange={(e) => setBrand(e.target.value)}
                placeholder="Mahindra / John Deere"
                className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
              />
            </div>

            <div>
              <label
                htmlFor="eq-model"
                className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
              >
                Model
              </label>
              <input
                id="eq-model"
                value={model}
                onChange={(e) => setModel(e.target.value)}
                placeholder="5050D"
                className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
              />
            </div>

            <div>
              <label
                htmlFor="eq-year"
                className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
              >
                Manufacturing Year
              </label>
              <input
                id="eq-year"
                type="number"
                min={1980}
                max={new Date().getFullYear() + 1}
                value={manufacturingYear}
                onChange={(e) => setManufacturingYear(e.target.value)}
                placeholder="2022"
                className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
              />
            </div>

            <div>
              <label
                htmlFor="eq-status"
                className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
              >
                Listing Status
              </label>
              <select
                id="eq-status"
                value={status}
                onChange={(e) =>
                  setStatus(e.target.value as "PUBLISHED" | "DRAFT")
                }
                className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
              >
                <option value="PUBLISHED">Published (Visible to farmers)</option>
                <option value="DRAFT">Draft (Hidden)</option>
              </select>
            </div>
          </div>

          {/* Pricing & Duration */}
          <div className="grid gap-4 border-t border-agri-border pt-5 sm:grid-cols-2">
            <div>
              <label
                htmlFor="eq-rate"
                className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
              >
                Daily Rental Price (INR)
              </label>
              <input
                id="eq-rate"
                type="number"
                min={1}
                step="0.01"
                required
                value={rentalPricePerDay}
                onChange={(e) => setRentalPricePerDay(e.target.value)}
                placeholder="1500"
                className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
              />
            </div>

            <div>
              <label
                htmlFor="eq-deposit"
                className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
              >
                Security Deposit (INR)
              </label>
              <input
                id="eq-deposit"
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
                htmlFor="eq-min-days"
                className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
              >
                Minimum Rental Days
              </label>
              <input
                id="eq-min-days"
                type="number"
                min={1}
                value={minimumRentalDays}
                onChange={(e) => setMinimumRentalDays(e.target.value)}
                className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
              />
            </div>

            <div>
              <label
                htmlFor="eq-max-days"
                className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
              >
                Maximum Rental Days (Optional)
              </label>
              <input
                id="eq-max-days"
                type="number"
                min={1}
                value={maximumRentalDays}
                onChange={(e) => setMaximumRentalDays(e.target.value)}
                placeholder="30"
                className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
              />
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-agri-border bg-agri-ivory p-4">
            <div className="text-xs text-agri-muted">
              Preview what a farmer pays on a 3-day booking including taxes and
              deposit.
            </div>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={handlePreviewPricing}
            >
              <Calculator className="h-3.5 w-3.5" />
              Preview 3-Day Total
            </Button>
          </div>

          {pricingPreview ? (
            <div className="rounded-lg border border-agri-forest/30 bg-agri-ivory p-4 text-xs">
              <div className="flex justify-between">
                <span>Base rental (3 days)</span>
                <span className="font-semibold">
                  {formatCurrencyINR(pricingPreview.baseRentalAmount)}
                </span>
              </div>
              <div className="mt-1 flex justify-between">
                <span>Service fee + GST</span>
                <span className="font-semibold">
                  {formatCurrencyINR(
                    pricingPreview.serviceFeeAmount + pricingPreview.taxAmount
                  )}
                </span>
              </div>
              <div className="mt-2 flex justify-between border-t border-agri-border pt-2 font-bold text-agri-forest">
                <span>Estimated Farmer Payable</span>
                <span>{formatCurrencyINR(pricingPreview.totalPayable)}</span>
              </div>
            </div>
          ) : null}

          {/* Pickup Address */}
          <div className="border-t border-agri-border pt-5">
            <div className="mb-2 flex items-center justify-between">
              <label
                htmlFor="eq-address"
                className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-agri-secondary"
              >
                <MapPin className="h-3.5 w-3.5" />
                Pickup Location Address
              </label>
              <button
                type="button"
                onClick={() => setShowNewAddress((prev) => !prev)}
                className="inline-flex items-center gap-1 text-xs font-semibold text-agri-forest hover:underline"
              >
                <Plus className="h-3.5 w-3.5" />
                {showNewAddress ? "Hide New Address" : "Add New Address"}
              </button>
            </div>

            {addresses.length > 0 ? (
              <select
                id="eq-address"
                value={addressId}
                onChange={(e) => setAddressId(e.target.value)}
                className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
              >
                <option value="">Select pickup address</option>
                {addresses.map((addr) => (
                  <option key={addr.addressId} value={addr.addressId}>
                    {addr.addressLine1}
                    {addr.districtName ? `, ${addr.districtName}` : ""} (
                    {addr.postalCode})
                  </option>
                ))}
              </select>
            ) : null}

            {showNewAddress ? (
              <div className="mt-3 grid gap-3 rounded-lg border border-agri-border bg-agri-ivory p-4 sm:grid-cols-2">
                <select
                  value={addrStateId}
                  onChange={(e) => setAddrStateId(e.target.value)}
                  className="h-10 rounded-md border border-agri-border bg-white px-3 text-sm"
                >
                  <option value="">Select State</option>
                  {states.map((s) => (
                    <option key={s.stateId} value={s.stateId}>
                      {s.stateName}
                    </option>
                  ))}
                </select>
                <select
                  value={addrDistrictId}
                  onChange={(e) => setAddrDistrictId(e.target.value)}
                  className="h-10 rounded-md border border-agri-border bg-white px-3 text-sm"
                >
                  <option value="">Select District</option>
                  {districts.map((d) => (
                    <option key={d.districtId} value={d.districtId}>
                      {d.districtName}
                    </option>
                  ))}
                </select>
                <input
                  value={addrLine1}
                  onChange={(e) => setAddrLine1(e.target.value)}
                  placeholder="Depot / Village Address"
                  className="h-10 rounded-md border border-agri-border bg-white px-3 text-sm"
                />
                <input
                  value={addrPostalCode}
                  onChange={(e) => setAddrPostalCode(e.target.value)}
                  placeholder="Postal Code (e.g. 641001)"
                  className="h-10 rounded-md border border-agri-border bg-white px-3 text-sm"
                />
                <div className="sm:col-span-2">
                  <Button
                    type="button"
                    size="sm"
                    variant="secondary"
                    onClick={handleCreateAddress}
                  >
                    Save Pickup Address
                  </Button>
                </div>
              </div>
            ) : null}
          </div>

          {/* Description & Image */}
          <div>
            <label
              htmlFor="eq-desc"
              className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
            >
              Description & Attachments
            </label>
            <textarea
              id="eq-desc"
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Include horsepower, compatible implements, fuel policy, and operator availability..."
              className="w-full rounded-md border border-agri-border bg-agri-ivory p-3 text-sm"
            />
          </div>

          <div>
            <span className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary">
              Equipment Photo
            </span>
            <label className="flex cursor-pointer items-center justify-center gap-2 rounded-lg border border-dashed border-agri-border-strong bg-agri-ivory p-5 text-sm font-medium text-agri-ink hover:border-agri-forest">
              <Camera className="h-4 w-4 text-agri-forest" />
              <span>
                {imageFile ? imageFile.name : "Upload equipment image (JPG/PNG/WebP)"}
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

          <Button type="submit" size="lg" className="w-full" disabled={loading}>
            <Save className="h-4 w-4" />
            {loading ? "Publishing Equipment..." : "Save & Publish Equipment"}
          </Button>
        </form>
      </div>
    </PortalShell>
  );
}
