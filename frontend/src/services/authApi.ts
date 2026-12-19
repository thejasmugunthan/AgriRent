import type {
  AuthSession,
  AuthUser,
  DistrictOption,
  StateOption,
  UserAddress,
} from "@/types/marketplace";
import {
  httpClient,
  setAccessToken,
  unwrapEnvelope,
} from "@/services/httpClient";

interface RawUser {
  userId?: number | string;
  UserId?: number | string;
  id?: number | string;
  firstName?: string;
  FirstName?: string;
  lastName?: string;
  LastName?: string;
  email?: string;
  Email?: string;
  phoneNumber?: string | null;
  PhoneNumber?: string | null;
  roles?: string[];
  Roles?: string[];
  avatarUrl?: string | null;
  AvatarUrl?: string | null;
}

interface RawAuthData {
  accessToken?: string;
  AccessToken?: string;
  user?: RawUser;
}

// Normalize a backend user object into the frontend AuthUser shape.
export function normalizeAuthUser(raw: RawUser): AuthUser {
  const rolesRaw = raw.roles ?? raw.Roles ?? [];
  return {
    userId: Number(raw.userId ?? raw.UserId ?? raw.id ?? 0),
    firstName: String(raw.firstName ?? raw.FirstName ?? ""),
    lastName: String(raw.lastName ?? raw.LastName ?? ""),
    email: String(raw.email ?? raw.Email ?? ""),
    phoneNumber: raw.phoneNumber ?? raw.PhoneNumber ?? null,
    roles: Array.isArray(rolesRaw) ? rolesRaw.map(String) : [],
    avatarUrl: raw.avatarUrl ?? raw.AvatarUrl ?? null,
  };
}

// Check whether an AuthUser holds an owner role.
export function isOwnerUser(user: AuthUser | null | undefined): boolean {
  if (!user) return false;
  return user.roles.some((r) =>
    ["OWNER", "EQUIPMENTOWNER", "EQUIPMENT_OWNER"].includes(r.toUpperCase())
  );
}

// Format an AuthUser's display name from first and last name.
export function formatUserName(user: AuthUser | null | undefined): string {
  if (!user) return "User";
  const full = `${user.firstName} ${user.lastName}`.trim();
  return full || user.email || "User";
}

// Register a new farmer or owner account via /api/v1/auth/register.
export async function registerUser(payload: {
  firstName: string;
  lastName: string;
  email: string;
  phoneNumber?: string;
  password: string;
  role: "FARMER" | "OWNER";
}): Promise<AuthSession> {
  const res = await httpClient.post("/auth/register", payload);
  const data = unwrapEnvelope<RawAuthData>(res.data);
  const accessToken = data.accessToken ?? data.AccessToken ?? "";
  if (accessToken) {
    setAccessToken(accessToken);
  }
  return {
    accessToken,
    user: normalizeAuthUser(data.user ?? {}),
  };
}

// Sign in an existing user via /api/v1/auth/login.
export async function loginUser(payload: {
  email: string;
  password: string;
}): Promise<AuthSession> {
  const res = await httpClient.post("/auth/login", payload);
  const data = unwrapEnvelope<RawAuthData>(res.data);
  const accessToken = data.accessToken ?? data.AccessToken ?? "";
  if (accessToken) {
    setAccessToken(accessToken);
  }
  return {
    accessToken,
    user: normalizeAuthUser(data.user ?? {}),
  };
}

// Refresh the access token and user session via /api/v1/auth/refresh.
export async function refreshSession(): Promise<AuthSession | null> {
  try {
    const res = await httpClient.post("/auth/refresh", {});
    const data = unwrapEnvelope<RawAuthData>(res.data);
    const accessToken = data.accessToken ?? data.AccessToken ?? "";
    if (accessToken) {
      setAccessToken(accessToken);
    }
    if (data.user) {
      return { accessToken, user: normalizeAuthUser(data.user) };
    }
    if (accessToken) {
      const me = await fetchAuthMe();
      return { accessToken, user: me.user };
    }
    return null;
  } catch {
    setAccessToken(null);
    return null;
  }
}

// Revoke the current session via /api/v1/auth/logout.
export async function logoutUser(): Promise<void> {
  try {
    await httpClient.post("/auth/logout", {});
  } finally {
    setAccessToken(null);
  }
}

// Fetch the currently authenticated user and access token from /api/v1/auth/me.
export async function fetchAuthMe(): Promise<AuthSession> {
  const res = await httpClient.get("/auth/me");
  const data = unwrapEnvelope<RawAuthData>(res.data);
  const accessToken = data.accessToken ?? data.AccessToken ?? "";
  if (accessToken) {
    setAccessToken(accessToken);
  }
  return {
    accessToken,
    user: normalizeAuthUser(data.user ?? {}),
  };
}

// Fetch the signed-in user's profile from /api/v1/users/me.
export async function fetchMyProfile(): Promise<AuthUser> {
  const res = await httpClient.get("/users/me");
  const data = unwrapEnvelope<RawUser>(res.data);
  return normalizeAuthUser(data);
}

// Update the signed-in user's profile via PATCH /api/v1/users/me.
export async function updateMyProfile(payload: {
  firstName?: string;
  lastName?: string;
  phoneNumber?: string | null;
}): Promise<AuthUser> {
  const res = await httpClient.patch("/users/me", payload);
  const data = unwrapEnvelope<RawUser>(res.data);
  return normalizeAuthUser(data);
}

interface RawAddress {
  addressId?: number;
  AddressId?: number;
  addressType?: string;
  AddressType?: string;
  addressLine1?: string;
  AddressLine1?: string;
  addressLine2?: string | null;
  AddressLine2?: string | null;
  village?: string | null;
  Village?: string | null;
  locality?: string | null;
  Locality?: string | null;
  districtId?: number;
  DistrictId?: number;
  districtName?: string | null;
  DistrictName?: string | null;
  stateId?: number | null;
  StateId?: number | null;
  stateName?: string | null;
  StateName?: string | null;
  postalCode?: string;
  PostalCode?: string;
  isDefault?: boolean;
  IsDefault?: boolean;
}

// Normalize a backend address record into the frontend UserAddress shape.
function normalizeAddress(raw: RawAddress): UserAddress {
  return {
    addressId: Number(raw.addressId ?? raw.AddressId ?? 0),
    addressType: String(raw.addressType ?? raw.AddressType ?? "FARM"),
    addressLine1: String(raw.addressLine1 ?? raw.AddressLine1 ?? ""),
    addressLine2: raw.addressLine2 ?? raw.AddressLine2 ?? null,
    village: raw.village ?? raw.Village ?? null,
    locality: raw.locality ?? raw.Locality ?? null,
    districtId: Number(raw.districtId ?? raw.DistrictId ?? 0),
    districtName: raw.districtName ?? raw.DistrictName ?? null,
    stateId: raw.stateId ?? raw.StateId ?? null,
    stateName: raw.stateName ?? raw.StateName ?? null,
    postalCode: String(raw.postalCode ?? raw.PostalCode ?? ""),
    isDefault: Boolean(raw.isDefault ?? raw.IsDefault),
  };
}

// List saved addresses for the signed-in user.
export async function fetchMyAddresses(): Promise<UserAddress[]> {
  const res = await httpClient.get("/users/me/addresses");
  const data = unwrapEnvelope<{ items?: RawAddress[] } | RawAddress[]>(res.data);
  const list = Array.isArray(data) ? data : data?.items ?? [];
  return list.map(normalizeAddress);
}

// Create a new address for the signed-in user.
export async function createMyAddress(payload: {
  addressType: string;
  addressLine1: string;
  addressLine2?: string;
  village?: string;
  locality?: string;
  districtId: number;
  postalCode: string;
  isDefault?: boolean;
}): Promise<UserAddress> {
  const res = await httpClient.post("/users/me/addresses", payload);
  const data = unwrapEnvelope<RawAddress>(res.data);
  return normalizeAddress(data);
}

// Update an existing user address by ID.
export async function updateMyAddress(
  addressId: number,
  payload: Partial<{
    addressType: string;
    addressLine1: string;
    addressLine2: string;
    village: string;
    locality: string;
    districtId: number;
    postalCode: string;
    isDefault: boolean;
  }>
): Promise<UserAddress> {
  const res = await httpClient.patch(`/users/me/addresses/${addressId}`, payload);
  const data = unwrapEnvelope<RawAddress>(res.data);
  return normalizeAddress(data);
}

// Delete an existing user address by ID.
export async function deleteMyAddress(addressId: number): Promise<void> {
  await httpClient.delete(`/users/me/addresses/${addressId}`);
}

// Fetch active Indian states from /api/v1/locations/states.
export async function fetchStates(): Promise<StateOption[]> {
  const res = await httpClient.get("/locations/states");
  const data = unwrapEnvelope<
    | { items?: Array<Record<string, unknown>> }
    | Array<Record<string, unknown>>
  >(res.data);
  const list = Array.isArray(data) ? data : data?.items ?? [];
  return list.map((s) => ({
    stateId: Number(s.stateId ?? s.StateId ?? 0),
    stateCode: String(s.stateCode ?? s.StateCode ?? ""),
    stateName: String(s.stateName ?? s.StateName ?? ""),
  }));
}

// Fetch active districts for a state from /api/v1/locations/districts.
export async function fetchDistricts(stateId: number): Promise<DistrictOption[]> {
  const res = await httpClient.get("/locations/districts", {
    params: { stateId },
  });
  const data = unwrapEnvelope<
    | { items?: Array<Record<string, unknown>> }
    | Array<Record<string, unknown>>
  >(res.data);
  const list = Array.isArray(data) ? data : data?.items ?? [];
  return list.map((d) => ({
    districtId: Number(d.districtId ?? d.DistrictId ?? 0),
    stateId: Number(d.stateId ?? d.StateId ?? stateId),
    districtName: String(d.districtName ?? d.DistrictName ?? ""),
  }));
}

// Upload a file via multipart POST /api/v1/uploads/files.
export async function uploadFile(file: File): Promise<{
  url: string;
  storageKey: string;
}> {
  const formData = new FormData();
  formData.append("file", file);
  const res = await httpClient.post("/uploads/files", formData, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  const data = unwrapEnvelope<{ url?: string; storageKey?: string }>(res.data);
  return {
    url: String(data?.url ?? ""),
    storageKey: String(data?.storageKey ?? ""),
  };
}
