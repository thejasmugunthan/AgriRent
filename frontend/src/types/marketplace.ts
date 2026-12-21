export type RentalModel = "HOURLY" | "DAILY" | "BOTH";
export type RentalType = "hourly" | "daily";

export interface PaginationMeta {
  page: number;
  pageSize: number;
  totalItems: number;
  totalPages: number;
  hasNextPage: boolean;
  hasPrevPage: boolean;
}

export interface EquipmentCategory {
  categoryId: number | string;
  categoryName: string;
  categorySlug: string;
  description?: string | null;
  parentCategoryId?: number | string | null;
  equipmentCount?: number | null;
  imageUrl?: string;
}

export interface EquipmentImage {
  equipmentImageId: number;
  imageUrl: string;
  altText?: string | null;
  displayOrder: number;
  isPrimary: boolean;
}

export interface EquipmentListing {
  id: string;
  name: string;
  slug?: string;
  brand?: string | null;
  model?: string | null;
  condition?: string;
  categoryId?: number | string;
  categoryName: string;
  categorySlug?: string;
  districtName?: string | null;
  stateName?: string | null;
  locationLabel: string;
  ownerId?: number | string;
  ownerName: string;
  ownerVerified?: boolean;
  rentalPrice: number;
  pricingUnit: "per day" | "per hour";
  rentalModel?: RentalModel;
  rentalPricePerDay?: number;
  rentalPricePerHour?: number | null;
  securityDeposit?: number;
  minimumRentalDays?: number;
  maximumRentalDays?: number | null;
  minimumRentalHours?: number;
  maximumRentalHours?: number | null;
  driverIncluded?: boolean;
  fuelIncluded?: boolean;
  transportationIncluded?: boolean;
  additionalHourlyCharge?: number;
  transportationCharge?: number;
  fuelCharge?: number;
  serviceArea?: string | null;
  operatingHoursStart?: string | null;
  operatingHoursEnd?: string | null;
  availableWeekdays?: string | null;
  bookingNoticeHours?: number;
  status: string;
  isAvailable: boolean;
  imageUrl?: string | null;
  averageRating?: number | null;
  reviewCount?: number | null;
}

export interface EquipmentDetail extends EquipmentListing {
  description: string;
  manufacturingYear?: number | null;
  addressId?: number | string | null;
  rowVersion?: string | null;
  images: EquipmentImage[];
}

export interface MarketplaceSearchParams {
  query?: string;
  category?: string;
  location?: string;
  startDate?: string;
  endDate?: string;
  page?: number;
  pageSize?: number;
}

export interface FeaturedReview {
  reviewId: string;
  reviewerName: string;
  locationLabel: string;
  equipmentName?: string;
  rating: number;
  title?: string | null;
  comment: string;
  createdAt?: string;
}

export interface IntelligenceRecommendation {
  equipmentId: string;
  equipmentName: string;
  categoryName: string;
  operationName: string;
  cropName?: string;
  locationLabel: string;
  availabilityStatus: string;
  isBookable: boolean;
  rentalPricePerDay: number;
  estimatedTotal?: number;
  reason: string;
}

export interface ApiResult<T> {
  data: T;
  source: "v1" | "empty";
  error?: string;
}

export interface AuthUser {
  userId: number;
  firstName: string;
  lastName: string;
  email: string;
  phoneNumber?: string | null;
  roles: string[];
  avatarUrl?: string | null;
}

export interface AuthSession {
  accessToken: string;
  user: AuthUser;
}

export interface StateOption {
  stateId: number;
  stateCode: string;
  stateName: string;
}

export interface DistrictOption {
  districtId: number;
  stateId: number;
  districtName: string;
}

export interface UserAddress {
  addressId: number;
  addressType: string;
  addressLine1: string;
  addressLine2?: string | null;
  village?: string | null;
  locality?: string | null;
  districtId: number;
  districtName?: string | null;
  stateId?: number | null;
  stateName?: string | null;
  postalCode: string;
  isDefault: boolean;
}

export interface AvailabilityBlock {
  availabilityBlockId: number;
  equipmentId: number;
  startAt: string;
  endAt: string;
  blockType: string;
  reason?: string | null;
}

export interface TimeSlot {
  startAt: string;
  endAt: string;
  startTime: string;
  endTime: string;
  available: boolean;
  reason?: string | null;
}

export interface BookingConflictSummary {
  startAt: string;
  endAt: string;
  status: string;
}

export interface AvailabilitySlotsResponse {
  equipmentId: number;
  date?: string;
  rentalType?: RentalType;
  operatingHours?: {
    start: string;
    end: string;
  };
  availableSlots: TimeSlot[];
  unavailableSlots: TimeSlot[];
  maintenanceBlocks: AvailabilityBlock[];
  bookingConflicts: BookingConflictSummary[];
  minimumDuration?: number;
  maximumDuration?: number | null;
}

export interface BookingCreateRequest {
  equipmentId: number;
  startAt: string;
  endAt: string;
  rentalType?: RentalType;
  rentalHours?: number;
  deliveryAddressId?: number;
  renterNotes?: string;
  includeTax?: boolean;
}

export interface BookingRecord {
  bookingId: number;
  bookingNumber: string;
  equipmentId: number;
  equipmentName: string;
  equipmentImageUrl?: string | null;
  categoryName?: string;
  renterId: number;
  renterName?: string;
  renterPhone?: string | null;
  ownerId?: number;
  ownerName?: string;
  ownerPhone?: string | null;
  startAt: string;
  endAt: string;
  rentalType?: RentalType | string;
  rentalDays: number;
  rentalHours?: number | null;
  rentalPricePerDay: number;
  rentalPricePerHour?: number | null;
  driverIncluded?: boolean;
  fuelIncluded?: boolean;
  transportationIncluded?: boolean;
  securityDeposit: number;
  subTotal: number;
  totalAmount: number;
  currencyCode: string;
  status: string;
  holdExpiresAt?: string | null;
  renterNotes?: string | null;
  cancellationReason?: string | null;
  createdAt?: string;
}

export interface MonthlyMetric {
  month: string;
  count: number;
  amount: number;
}

export interface TopMachineMetric {
  equipmentId: number;
  equipmentName: string;
  bookingsCount: number;
  totalEarnings: number;
}

export interface CategoryMetric {
  categoryName: string;
  count: number;
  totalSpent: number;
}

export interface OwnerAnalyticsData {
  totalEarnings: number;
  totalBookings: number;
  completedBookings: number;
  activeBookings: number;
  pendingBookings: number;
  monthlyMetrics: MonthlyMetric[];
  topMachines: TopMachineMetric[];
}

export interface FarmerAnalyticsData {
  totalSpent: number;
  totalBookings: number;
  completedBookings: number;
  activeBookings: number;
  monthlyMetrics: MonthlyMetric[];
  categoryBreakdown: CategoryMetric[];
}

export interface ConversationParticipantSummary {
  userId: number;
  fullName: string;
  role?: string;
}

export interface ConversationSummary {
  conversationId: number;
  conversationType: string;
  bookingId?: number | null;
  subject?: string | null;
  otherParticipant?: ConversationParticipantSummary | null;
  lastMessageText?: string | null;
  lastMessageAt?: string | null;
  unreadCount: number;
}

export interface ChatMessage {
  messageId: number;
  conversationId: number;
  senderId: number;
  senderName?: string;
  messageType: string;
  messageContent: string;
  attachmentUrl?: string | null;
  sentAt: string;
}

export interface CropItem {
  cropId: number;
  cropName: string;
  scientificName?: string | null;
  cropType: string;
  description?: string | null;
}

export interface CropOperationCategory {
  categoryId: number;
  categoryName: string;
  categorySlug: string;
  isRecommended: boolean;
  priority: number;
}

export interface CropOperation {
  cropOperationId: number;
  cropId: number;
  operationName: string;
  operationCode: string;
  description?: string | null;
  sequenceOrder: number;
  equipmentCategories: CropOperationCategory[];
}

export interface PricingLineItem {
  chargeType: string;
  description: string;
  quantity: number;
  unitPrice: number;
  amount: number;
  isRefundable: boolean;
}

export interface PricingBreakdown {
  currencyCode: string;
  rentalType?: RentalType;
  rentalDays: number;
  rentalHours?: number | null;
  rentalPricePerDay: number;
  rentalPricePerHour?: number | null;
  baseRentalAmount: number;
  driverIncluded?: boolean;
  transportationCharge?: number;
  fuelCharge?: number;
  additionalCharges?: number;
  securityDeposit: number;
  bookingChargesTotal: number;
  serviceFeeAmount: number;
  discountTotal: number;
  taxableAmount: number;
  taxRateBps: number;
  taxAmount: number;
  netRentalCost: number;
  totalPayable: number;
  estimatedTotal?: number;
  lineItems: PricingLineItem[];
  priceSource: "DATABASE_LISTING" | "OWNER_LISTED_INPUT";
  notes: string[];
}
