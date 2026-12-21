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
  buildRentalPayload,
  createOwnerEquipment,
  type RentalConfigurationFormState,
  validateRentalConfiguration,
  WEEKDAY_OPTIONS,
} from "@/services/ownerApi";
import { formatCurrencyINR } from "@/lib/utils";
import type {
  DistrictOption,
  EquipmentCategory,
  PricingBreakdown,
  RentalModel,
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
  const [rentalModel, setRentalModel] = useState<RentalModel>("DAILY");
  const [hourlyPrice, setHourlyPrice] = useState("");
  const [rentalPricePerDay, setRentalPricePerDay] = useState("");
  const [securityDeposit, setSecurityDeposit] = useState("0");
  const [minimumRentalDays, setMinimumRentalDays] = useState("1");
  const [maximumRentalDays, setMaximumRentalDays] = useState("");
  const [minimumRentalHours, setMinimumRentalHours] = useState("1");
  const [maximumRentalHours, setMaximumRentalHours] = useState("");
  const [driverIncluded, setDriverIncluded] = useState(false);
  const [fuelIncluded, setFuelIncluded] = useState(false);
  const [transportationIncluded, setTransportationIncluded] = useState(false);
  const [additionalHourlyCharge, setAdditionalHourlyCharge] = useState("0");
  const [transportationCharge, setTransportationCharge] = useState("0");
  const [fuelCharge, setFuelCharge] = useState("0");
  const [serviceArea, setServiceArea] = useState("");
  const [operatingHoursStart, setOperatingHoursStart] = useState("06:00");
  const [operatingHoursEnd, setOperatingHoursEnd] = useState("19:00");
  const [availableWeekdays, setAvailableWeekdays] = useState<string[]>([
    ...WEEKDAY_OPTIONS,
  ]);
  const [bookingNoticeHours, setBookingNoticeHours] = useState("0");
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

  const rentalConfigState: RentalConfigurationFormState = {
    rentalModel,
    hourlyPrice,
    dailyPrice: rentalPricePerDay,
    minimumRentalDays,
    maximumRentalDays,
    minimumRentalHours,
    maximumRentalHours,
    driverIncluded,
    fuelIncluded,
    transportationIncluded,
    additionalHourlyCharge,
    transportationCharge,
    fuelCharge,
    securityDeposit,
    serviceArea,
    operatingHoursStart,
    operatingHoursEnd,
    availableWeekdays,
    bookingNoticeHours,
  };

  const toggleWeekday = (day: string) => {
    setAvailableWeekdays((prev) =>
      prev.includes(day) ? prev.filter((d) => d !== day) : [...prev, day]
    );
  };

  // Preview deterministic pricing breakdown for a sample 3-day booking.
  const handlePreviewPricing = async () => {
    const rate =
      rentalModel === "HOURLY"
        ? Number(hourlyPrice) * 8
        : Number(rentalPricePerDay);
    if (!rate || rate <= 0) {
      setError("Enter a valid rental rate to preview pricing.");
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
    const validationError = validateRentalConfiguration(rentalConfigState);
    if (validationError) {
      setError(validationError);
      return;
    }

    setLoading(true);
    try {
      const rentalPayload = buildRentalPayload(rentalConfigState);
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
        ...rentalPayload,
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

          {/* Rental Configuration */}
          <div className="space-y-5 border-t border-agri-border pt-5">
            <div>
              <h2 className="font-display text-base font-bold text-agri-ink">
                Rental Configuration
              </h2>
              <p className="mt-0.5 text-xs text-agri-muted">
                Choose hourly (typically with driver), daily (typically without
                driver), or both models.
              </p>
            </div>

            <div>
              <label
                htmlFor="eq-rental-model"
                className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
              >
                Rental Model
              </label>
              <select
                id="eq-rental-model"
                value={rentalModel}
                onChange={(e) => {
                  const next = e.target.value as RentalModel;
                  setRentalModel(next);
                  if (next === "HOURLY") setDriverIncluded(true);
                }}
                className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
              >
                <option value="HOURLY">Hourly Rental (With Driver)</option>
                <option value="DAILY">Daily Rental (Without Driver)</option>
                <option value="BOTH">Both Hourly &amp; Daily</option>
              </select>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              {rentalModel === "HOURLY" || rentalModel === "BOTH" ? (
                <>
                  <div>
                    <label
                      htmlFor="eq-hourly-rate"
                      className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                    >
                      Hourly Price (INR)
                    </label>
                    <input
                      id="eq-hourly-rate"
                      type="number"
                      min={1}
                      step="0.01"
                      required
                      value={hourlyPrice}
                      onChange={(e) => setHourlyPrice(e.target.value)}
                      placeholder="450"
                      className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                    />
                  </div>
                  <div>
                    <label
                      htmlFor="eq-add-hourly"
                      className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                    >
                      Additional Hourly Charge (INR)
                    </label>
                    <input
                      id="eq-add-hourly"
                      type="number"
                      min={0}
                      step="0.01"
                      value={additionalHourlyCharge}
                      onChange={(e) => setAdditionalHourlyCharge(e.target.value)}
                      className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                    />
                  </div>
                  <div>
                    <label
                      htmlFor="eq-min-hours"
                      className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                    >
                      Minimum Rental Hours
                    </label>
                    <input
                      id="eq-min-hours"
                      type="number"
                      min={1}
                      value={minimumRentalHours}
                      onChange={(e) => setMinimumRentalHours(e.target.value)}
                      className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                    />
                  </div>
                  <div>
                    <label
                      htmlFor="eq-max-hours"
                      className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                    >
                      Maximum Rental Hours (Optional)
                    </label>
                    <input
                      id="eq-max-hours"
                      type="number"
                      min={1}
                      value={maximumRentalHours}
                      onChange={(e) => setMaximumRentalHours(e.target.value)}
                      placeholder="12"
                      className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                    />
                  </div>
                  <div>
                    <label
                      htmlFor="eq-op-start"
                      className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                    >
                      Operating Hours Start
                    </label>
                    <input
                      id="eq-op-start"
                      type="time"
                      value={operatingHoursStart}
                      onChange={(e) => setOperatingHoursStart(e.target.value)}
                      className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                    />
                  </div>
                  <div>
                    <label
                      htmlFor="eq-op-end"
                      className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                    >
                      Operating Hours End
                    </label>
                    <input
                      id="eq-op-end"
                      type="time"
                      value={operatingHoursEnd}
                      onChange={(e) => setOperatingHoursEnd(e.target.value)}
                      className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                    />
                  </div>
                </>
              ) : null}

              {rentalModel === "DAILY" || rentalModel === "BOTH" ? (
                <>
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
                </>
              ) : null}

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
                  htmlFor="eq-notice-hours"
                  className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                >
                  Booking Notice Hours
                </label>
                <input
                  id="eq-notice-hours"
                  type="number"
                  min={0}
                  value={bookingNoticeHours}
                  onChange={(e) => setBookingNoticeHours(e.target.value)}
                  className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                />
              </div>

              <div className="sm:col-span-2">
                <label
                  htmlFor="eq-service-area"
                  className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                >
                  Service Area (Taluks / Radius)
                </label>
                <input
                  id="eq-service-area"
                  value={serviceArea}
                  onChange={(e) => setServiceArea(e.target.value)}
                  placeholder="e.g. Mandya, Maddur, Pandavapura (25 km radius)"
                  className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                />
              </div>
            </div>

            {/* Inclusions & Extra Charges */}
            <div className="grid gap-3 rounded-lg border border-agri-border bg-agri-ivory/60 p-4 sm:grid-cols-3">
              <label className="flex items-center gap-2 text-sm font-medium text-agri-ink">
                <input
                  type="checkbox"
                  checked={driverIncluded}
                  onChange={(e) => setDriverIncluded(e.target.checked)}
                  className="h-4 w-4 rounded border-agri-border text-agri-forest"
                />
                Driver Included
              </label>
              <label className="flex items-center gap-2 text-sm font-medium text-agri-ink">
                <input
                  type="checkbox"
                  checked={fuelIncluded}
                  onChange={(e) => setFuelIncluded(e.target.checked)}
                  className="h-4 w-4 rounded border-agri-border text-agri-forest"
                />
                Fuel Included
              </label>
              <label className="flex items-center gap-2 text-sm font-medium text-agri-ink">
                <input
                  type="checkbox"
                  checked={transportationIncluded}
                  onChange={(e) => setTransportationIncluded(e.target.checked)}
                  className="h-4 w-4 rounded border-agri-border text-agri-forest"
                />
                Transportation Included
              </label>
            </div>

            {!fuelIncluded || !transportationIncluded ? (
              <div className="grid gap-4 sm:grid-cols-2">
                {!fuelIncluded ? (
                  <div>
                    <label
                      htmlFor="eq-fuel-charge"
                      className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                    >
                      Fuel Charge (INR)
                    </label>
                    <input
                      id="eq-fuel-charge"
                      type="number"
                      min={0}
                      step="0.01"
                      value={fuelCharge}
                      onChange={(e) => setFuelCharge(e.target.value)}
                      className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                    />
                  </div>
                ) : null}
                {!transportationIncluded ? (
                  <div>
                    <label
                      htmlFor="eq-transport-charge"
                      className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                    >
                      Transportation Charge (INR)
                    </label>
                    <input
                      id="eq-transport-charge"
                      type="number"
                      min={0}
                      step="0.01"
                      value={transportationCharge}
                      onChange={(e) => setTransportationCharge(e.target.value)}
                      className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                    />
                  </div>
                ) : null}
              </div>
            ) : null}

            <div>
              <span className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary">
                Available Weekdays
              </span>
              <div className="flex flex-wrap gap-2">
                {WEEKDAY_OPTIONS.map((day) => {
                  const selected = availableWeekdays.includes(day);
                  return (
                    <button
                      key={day}
                      type="button"
                      onClick={() => toggleWeekday(day)}
                      className={`rounded-md border px-3 py-1.5 text-xs font-semibold transition-colors ${
                        selected
                          ? "border-agri-forest bg-agri-forest text-white"
                          : "border-agri-border bg-agri-ivory text-agri-muted hover:text-agri-ink"
                      }`}
                    >
                      {day}
                    </button>
                  );
                })}
              </div>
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
