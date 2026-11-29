export interface LstmPredictionResult {
  prediction_id: number;
  vehicle_id: number;
  component_id: number;
  model: string;
  uncertainty_method: string;
  predicted_rul_days: number;
  uncertainty_days: number;
  lower_bound_days: number;
  upper_bound_days: number;
  mc_samples: number;
}

export interface FailureProbabilityResult {
  vehicle_id?: number;
  component_id?: number;
  predicted_rul: number;
  uncertainty: number;
  failure_probability: number;
  risk_level: string;
  created_at?: string;
}

export interface ShapExplanationResult {
  vehicle_id: number;
  component_id: number;
  predicted_rul_days: number;
  explanation: {
    temperature: number;
    thickness: number;
    braking_frequency: number;
    mileage: number;
  };
  most_influential_feature: string;
}

export interface RulUncertaintyResult {
  vehicle_id: number;
  component_id: number;
  predicted_rul_days: number;
  uncertainty_days: number;
  rul_lower_bound: number;
  rul_upper_bound: number;
  individual_predictions: number[];
  uncertainty_id: number;
}

export interface RandomForestRulResult {
  vehicle_id: number;
  component_id: number;
  predicted_rul_days: number;
  model: string;
  prediction_id: number;
}

export interface PersistedRulUncertainty {
  id: number;
  vehicle_id: number;
  component_id: number;
  predicted_rul: number;
  uncertainty: number;
  lower_bound: number;
  upper_bound: number;
  prediction_timestamp: string;
  model_name: string;
  uncertainty_method: string;
}

export interface PersistedFailureProbability {
  id: number;
  vehicle_id: number;
  component_id: number;
  predicted_rul: number;
  uncertainty: number;
  failure_probability: number;
  risk_level: string;
  created_at: string;
}

export interface SemanticError {
  error: string;
}