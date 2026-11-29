export interface Vendor {
  vendor_id: string;
  vendor_name: string;
  score: number;
  price: number;
  stock_quantity: number;
  lead_time_days: number;
  rating: number;
  warranty_months: number;
  rank?: number;
  score_breakdown?: {
    weights: Record<string, number>;
    normalized_scores: Record<string, number>;
    weighted_contributions: Record<string, number>;
  };
}

export interface VendorRecommendation {
  vendor_recommendation_id: number;
  run_id: string;
  vehicle_id: number;
  vehicle_identifier: string;
  component_id: number;
  component_serial_number: string | null;
  component_type: string | null;
  maintenance_priority: string;
  recommendation_id: number;
  best_vendor: Vendor | null;
  ranked_vendors: Vendor[];
  score_breakdown: Vendor['score_breakdown'] | null;
  reasoning: string;
  evidence: string[];
  stale_assessment: boolean;
  confidence: string | null;
  status: string;
  created_at: string;
}

export interface VendorOptimizationRun {
  run_id: string;
  generated_at: string;
  currency: string;
  summary: {
    components_processed: number;
    vendors_recommended: number;
    no_eligible_vendor: number;
    skipped: number;
    vendor_issues: number;
    currency: string;
  };
  recommendations: VendorRecommendation[];
  skipped: { vehicle_id: number; vehicle_identifier: string; component_id: number; reason: string }[];
  vendor_issues: { vehicle_id: number; component_id: number; vendor_id: string | null; reason: string }[];
}