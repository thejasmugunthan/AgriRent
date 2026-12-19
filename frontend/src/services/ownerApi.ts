import type {
  AvailabilityBlock,
  EquipmentDetail,
  EquipmentListing,
} from "@/types/marketplace";
import { httpClient, unwrapEnvelope } from "@/services/httpClient";
import {
  mapV1Equipment,
  type RawV1Equipment,
} from "@/services/marketplaceApi";

export interface CreateEquipmentPayload {
  categoryId: number;
  addressId: number;
  equipmentName: string;
  description: string;
  brand?: string;
  model?: string;
  manufacturingYear?: number;
  condition: string;
  rentalPricePerDay: number;
  securityDeposit?: number;
  minimumRentalDays?: number;
  maximumRentalDays?: number | null;
  status?: "DRAFT" | "PENDING_APPROVAL" | "PUBLISHED" | "UNAVAILABLE";
}

export interface UpdateEquipmentPayload extends Partial<CreateEquipmentPayload> {
  rowVersion?: string | null;
}

// Fetch all equipment listings owned by the signed-in owner.
export async function fetchOwnerEquipment(): Promise<EquipmentListing[]> {
  const res = await httpClient.get("/equipment/owner/me");
  const data = unwrapEnvelope<{ items?: RawV1Equipment[] } | RawV1Equipment[]>(
    res.data
  );
  const list = Array.isArray(data) ? data : data?.items ?? [];
  return list.map(mapV1Equipment);
}

// Create a new equipment listing via POST /api/v1/equipment.
export async function createOwnerEquipment(
  payload: CreateEquipmentPayload
): Promise<EquipmentDetail> {
  const res = await httpClient.post("/equipment", payload);
  const raw = unwrapEnvelope<RawV1Equipment>(res.data);
  const mapped = mapV1Equipment(raw);
  return {
    ...mapped,
    description: String(raw.Description ?? raw.description ?? payload.description),
    manufacturingYear: raw.ManufacturingYear ?? raw.manufacturingYear ?? null,
    addressId: raw.AddressId ?? raw.addressId ?? payload.addressId,
    rowVersion: raw.RowVersion ?? raw.rowVersion ?? null,
    images: [],
  };
}

// Update an existing equipment listing via PATCH /api/v1/equipment/{id}.
export async function updateOwnerEquipment(
  equipmentId: number | string,
  payload: UpdateEquipmentPayload
): Promise<EquipmentListing> {
  const res = await httpClient.patch(`/equipment/${equipmentId}`, payload);
  const raw = unwrapEnvelope<RawV1Equipment>(res.data);
  return mapV1Equipment(raw);
}

// Delete an equipment listing via DELETE /api/v1/equipment/{id}.
export async function deleteOwnerEquipment(
  equipmentId: number | string
): Promise<void> {
  await httpClient.delete(`/equipment/${equipmentId}`);
}

// Attach an uploaded image URL and storageKey to an equipment listing.
export async function addEquipmentImage(
  equipmentId: number | string,
  payload: {
    imageUrl: string;
    storageKey: string;
    altText?: string;
    displayOrder?: number;
    isPrimary?: boolean;
  }
): Promise<void> {
  await httpClient.post(`/equipment/${equipmentId}/images`, payload);
}

// Create a maintenance or owner availability block for an equipment listing.
export async function createAvailabilityBlock(
  equipmentId: number | string,
  payload: {
    startAt: string;
    endAt: string;
    blockType: string;
    reason?: string;
  }
): Promise<AvailabilityBlock> {
  const res = await httpClient.post(
    `/availability/equipment/${equipmentId}`,
    payload
  );
  const raw = unwrapEnvelope<Record<string, unknown>>(res.data);
  return {
    availabilityBlockId: Number(
      raw.availabilityBlockId ?? raw.AvailabilityBlockId ?? 0
    ),
    equipmentId: Number(raw.equipmentId ?? raw.EquipmentId ?? equipmentId),
    startAt: String(raw.startAt ?? raw.StartAt ?? payload.startAt),
    endAt: String(raw.endAt ?? raw.EndAt ?? payload.endAt),
    blockType: String(raw.blockType ?? raw.BlockType ?? payload.blockType),
    reason: (raw.reason ?? raw.Reason ?? payload.reason ?? null) as
      | string
      | null,
  };
}

// Remove an availability block by block ID.
export async function deleteAvailabilityBlock(
  equipmentId: number | string,
  blockId: number
): Promise<void> {
  await httpClient.delete(
    `/availability/equipment/${equipmentId}/${blockId}`
  );
}
