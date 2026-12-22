export interface ComponentPredictionInterval {
  level?: number;
  lower: number;
  upper: number;
  method: string;
  valid_samples?: number;
}

export interface ComponentAbnormalFlag {
  code: string;
  severity: string;
  metric: string;
  value: number;
  threshold: number;
  message: string;
}

export interface ComponentPredictionResult {
  vehicle_id: number;
  component_id: number;
  component_type: string;
  status: string;
  prediction_available: boolean;
  prediction_value: number | null;
  unit: string | null;
  interval: ComponentPredictionInterval | null;
  data_sufficiency: Record<string, unknown>;
  quality_flags: string[];
  reasons: string[];
  model: {
    name: string;
    type?: string;
    method?: string;
    version: string;
  };
  explanation: Record<string, unknown>;
  abnormal_flags: ComponentAbnormalFlag[];
  details: Record<string, unknown>;
  assumptions: string[];
  data_provenance: string;
  uses_generated_training_data: boolean;
  synthetic_data_caveat: string;
}
