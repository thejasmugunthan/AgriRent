import React, { useCallback, useEffect, useState } from "react";
import { MapPin, Plus, Save, Trash2, User } from "lucide-react";
import { PortalShell } from "@/components/PortalNavbar";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { useAuth } from "@/hooks/useAuth";
import {
  createMyAddress,
  deleteMyAddress,
  fetchDistricts,
  fetchMyAddresses,
  fetchMyProfile,
  fetchStates,
  updateMyAddress,
  updateMyProfile,
} from "@/services/authApi";
import { extractApiError } from "@/services/httpClient";
import type {
  DistrictOption,
  StateOption,
  UserAddress,
} from "@/types/marketplace";

// Render the user profile and saved addresses management page.
export default function Profile() {
  const { refreshUser } = useAuth();

  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [email, setEmail] = useState("");
  const [phoneNumber, setPhoneNumber] = useState("");
  const [roles, setRoles] = useState<string[]>([]);

  const [addresses, setAddresses] = useState<UserAddress[]>([]);
  const [states, setStates] = useState<StateOption[]>([]);
  const [districts, setDistricts] = useState<DistrictOption[]>([]);

  const [addressType, setAddressType] = useState("PICKUP");
  const [stateId, setStateId] = useState("");
  const [districtId, setDistrictId] = useState("");
  const [addressLine1, setAddressLine1] = useState("");
  const [village, setVillage] = useState("");
  const [postalCode, setPostalCode] = useState("");
  const [isDefault, setIsDefault] = useState(false);

  const [loading, setLoading] = useState(true);
  const [savingProfile, setSavingProfile] = useState(false);
  const [savingAddress, setSavingAddress] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Load user profile, saved addresses, and active states.
  const loadAccountData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [profile, addressList, stateList] = await Promise.all([
        fetchMyProfile(),
        fetchMyAddresses().catch(() => [] as UserAddress[]),
        fetchStates().catch(() => [] as StateOption[]),
      ]);
      setFirstName(profile.firstName);
      setLastName(profile.lastName);
      setEmail(profile.email);
      setPhoneNumber(profile.phoneNumber ?? "");
      setRoles(profile.roles);
      setAddresses(addressList);
      setStates(stateList);
    } catch (err) {
      setError(extractApiError(err, "Unable to load profile information."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAccountData();
  }, [loadAccountData]);

  useEffect(() => {
    if (!stateId) {
      setDistricts([]);
      setDistrictId("");
      return;
    }
    fetchDistricts(Number(stateId))
      .then((list) => {
        setDistricts(list);
        if (list[0]) setDistrictId(String(list[0].districtId));
      })
      .catch(() => setDistricts([]));
  }, [stateId]);

  // Save updated personal profile fields via PATCH /api/v1/users/me.
  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingProfile(true);
    setError(null);
    setNotice(null);
    try {
      await updateMyProfile({
        firstName: firstName.trim(),
        lastName: lastName.trim(),
        phoneNumber: phoneNumber.trim() || null,
      });
      await refreshUser();
      setNotice("Profile updated.");
    } catch (err) {
      setError(extractApiError(err, "Unable to update profile."));
    } finally {
      setSavingProfile(false);
    }
  };

  // Create a new saved address via POST /api/v1/users/me/addresses.
  const handleAddAddress = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!districtId || !addressLine1.trim() || !postalCode.trim()) {
      setError("State, district, street address, and pincode are required.");
      return;
    }
    setSavingAddress(true);
    setError(null);
    setNotice(null);
    try {
      const created = await createMyAddress({
        addressType,
        addressLine1: addressLine1.trim(),
        village: village.trim() || undefined,
        districtId: Number(districtId),
        postalCode: postalCode.trim(),
        isDefault: isDefault || addresses.length === 0,
      });
      setAddresses((prev) =>
        created.isDefault
          ? [...prev.map((a) => ({ ...a, isDefault: false })), created]
          : [...prev, created]
      );
      setAddressLine1("");
      setVillage("");
      setPostalCode("");
      setIsDefault(false);
      setNotice("Address saved.");
    } catch (err) {
      setError(extractApiError(err, "Unable to save address."));
    } finally {
      setSavingAddress(false);
    }
  };

  // Promote an existing address to the user's default address.
  const handleSetDefault = async (addressId: number) => {
    setError(null);
    try {
      await updateMyAddress(addressId, { isDefault: true });
      setAddresses((prev) =>
        prev.map((a) => ({ ...a, isDefault: a.addressId === addressId }))
      );
    } catch (err) {
      setError(extractApiError(err, "Unable to update default address."));
    }
  };

  // Delete a saved address by ID.
  const handleDeleteAddress = async (addressId: number) => {
    setError(null);
    try {
      await deleteMyAddress(addressId);
      setAddresses((prev) => prev.filter((a) => a.addressId !== addressId));
    } catch (err) {
      setError(extractApiError(err, "Unable to delete address."));
    }
  };

  return (
    <PortalShell>
      <div className="mx-auto max-w-4xl space-y-6">
        <div>
          <h1 className="font-display text-2xl font-extrabold text-agri-ink sm:text-3xl">
            Account Profile & Addresses
          </h1>
          <p className="mt-1 text-sm text-agri-muted">
            Manage your contact information and farm or equipment pickup
            locations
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

        {loading ? (
          <div className="rounded-xl border border-agri-border bg-white p-10 text-center text-sm text-agri-muted">
            Loading profile...
          </div>
        ) : (
          <>
            {/* Personal Details */}
            <form
              onSubmit={handleSaveProfile}
              className="rounded-xl border border-agri-border-strong bg-white p-6 shadow-card sm:p-8"
            >
              <div className="mb-6 flex flex-wrap items-center justify-between gap-4 border-b border-agri-border pb-5">
                <div className="flex items-center gap-3">
                  <div className="flex h-12 w-12 items-center justify-center rounded-full bg-agri-forest text-white">
                    <User className="h-6 w-6" />
                  </div>
                  <div>
                    <h2 className="font-display text-lg font-bold text-agri-ink">
                      {firstName} {lastName}
                    </h2>
                    <p className="text-xs text-agri-muted">{email}</p>
                  </div>
                </div>
                <div className="flex gap-2">
                  {roles.map((r) => (
                    <Badge key={r} variant="lime">
                      {r}
                    </Badge>
                  ))}
                </div>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label
                    htmlFor="prof-first"
                    className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                  >
                    First Name
                  </label>
                  <input
                    id="prof-first"
                    required
                    value={firstName}
                    onChange={(e) => setFirstName(e.target.value)}
                    className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                  />
                </div>
                <div>
                  <label
                    htmlFor="prof-last"
                    className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                  >
                    Last Name
                  </label>
                  <input
                    id="prof-last"
                    required
                    value={lastName}
                    onChange={(e) => setLastName(e.target.value)}
                    className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                  />
                </div>
                <div>
                  <label
                    htmlFor="prof-email"
                    className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                  >
                    Email Address
                  </label>
                  <input
                    id="prof-email"
                    disabled
                    value={email}
                    className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory-muted px-3 text-sm text-agri-muted"
                  />
                </div>
                <div>
                  <label
                    htmlFor="prof-phone"
                    className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-agri-secondary"
                  >
                    Phone Number
                  </label>
                  <input
                    id="prof-phone"
                    value={phoneNumber}
                    onChange={(e) => setPhoneNumber(e.target.value)}
                    placeholder="+91 9876543210"
                    className="h-10 w-full rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                  />
                </div>
              </div>

              <div className="mt-5">
                <Button type="submit" disabled={savingProfile}>
                  <Save className="h-4 w-4" />
                  {savingProfile ? "Saving..." : "Save Profile"}
                </Button>
              </div>
            </form>

            {/* Saved Addresses */}
            <section className="rounded-xl border border-agri-border bg-white p-6 shadow-subtle sm:p-8">
              <h2 className="flex items-center gap-2 font-display text-lg font-bold text-agri-ink">
                <MapPin className="h-5 w-5 text-agri-forest" />
                Saved Addresses ({addresses.length})
              </h2>

              {addresses.length > 0 ? (
                <div className="mt-4 grid gap-3 sm:grid-cols-2">
                  {addresses.map((addr) => (
                    <div
                      key={addr.addressId}
                      className="flex flex-col justify-between rounded-lg border border-agri-border bg-agri-ivory p-4"
                    >
                      <div>
                        <div className="flex items-center justify-between gap-2">
                          <Badge variant={addr.isDefault ? "lime" : "neutral"}>
                            {addr.addressType}
                            {addr.isDefault ? " • Default" : ""}
                          </Badge>
                          <button
                            type="button"
                            onClick={() => handleDeleteAddress(addr.addressId)}
                            aria-label="Delete address"
                            className="rounded p-1 text-[#a8322d] hover:bg-red-50"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                        <p className="mt-2 text-sm font-semibold text-agri-ink">
                          {addr.addressLine1}
                        </p>
                        <p className="text-xs text-agri-muted">
                          {[addr.village, addr.districtName, addr.stateName]
                            .filter(Boolean)
                            .join(", ")}{" "}
                          {addr.postalCode}
                        </p>
                      </div>
                      {!addr.isDefault ? (
                        <button
                          type="button"
                          onClick={() => handleSetDefault(addr.addressId)}
                          className="mt-3 text-left text-xs font-semibold text-agri-forest hover:underline"
                        >
                          Set as default
                        </button>
                      ) : null}
                    </div>
                  ))}
                </div>
              ) : null}

              <form
                onSubmit={handleAddAddress}
                className="mt-6 space-y-4 border-t border-agri-border pt-6"
              >
                <h3 className="flex items-center gap-1.5 text-sm font-bold text-agri-ink">
                  <Plus className="h-4 w-4 text-agri-forest" />
                  Add New Address
                </h3>
                <div className="grid gap-3 sm:grid-cols-3">
                  <select
                    value={addressType}
                    onChange={(e) => setAddressType(e.target.value)}
                    className="h-10 rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                  >
                    <option value="PICKUP">Equipment Depot / Pickup</option>
                    <option value="DELIVERY">Farm / Delivery</option>
                    <option value="BUSINESS">Business</option>
                    <option value="HOME">Home</option>
                  </select>
                  <select
                    value={stateId}
                    onChange={(e) => setStateId(e.target.value)}
                    className="h-10 rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                  >
                    <option value="">Select State</option>
                    {states.map((s) => (
                      <option key={s.stateId} value={s.stateId}>
                        {s.stateName}
                      </option>
                    ))}
                  </select>
                  <select
                    value={districtId}
                    onChange={(e) => setDistrictId(e.target.value)}
                    className="h-10 rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                  >
                    <option value="">Select District</option>
                    {districts.map((d) => (
                      <option key={d.districtId} value={d.districtId}>
                        {d.districtName}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="grid gap-3 sm:grid-cols-3">
                  <input
                    value={addressLine1}
                    onChange={(e) => setAddressLine1(e.target.value)}
                    placeholder="Street / Survey No. / Landmark"
                    className="h-10 rounded-md border border-agri-border bg-agri-ivory px-3 text-sm sm:col-span-2"
                  />
                  <input
                    value={postalCode}
                    onChange={(e) => setPostalCode(e.target.value)}
                    placeholder="Pincode (e.g. 641001)"
                    className="h-10 rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                  />
                </div>

                <div className="flex flex-wrap items-center justify-between gap-3">
                  <input
                    value={village}
                    onChange={(e) => setVillage(e.target.value)}
                    placeholder="Village / Locality (Optional)"
                    className="h-10 flex-1 rounded-md border border-agri-border bg-agri-ivory px-3 text-sm"
                  />
                  <label className="inline-flex items-center gap-2 text-xs font-medium text-agri-ink">
                    <input
                      type="checkbox"
                      checked={isDefault}
                      onChange={(e) => setIsDefault(e.target.checked)}
                      className="accent-agri-forest"
                    />
                    Default address
                  </label>
                  <Button type="submit" size="sm" disabled={savingAddress}>
                    {savingAddress ? "Saving..." : "Save Address"}
                  </Button>
                </div>
              </form>
            </section>
          </>
        )}
      </div>
    </PortalShell>
  );
}
