export interface DemoMeta {
  title: string;
  subtitle: string;
  adapter: string;
  modelId: string;
  summaryStyle: string;
  requiresUpstream: boolean;
  defaultUpstreamBaseUrl: string;
  defaultUpstreamModel: string;
  sampleDialogue: string;
  samplePreviousMemory: string;
  notes: string[];
}

export interface CompressRequest {
  dialogue: string;
  previousMemory: string;
  upstreamBaseUrl: string;
  modelNameOverride: string;
}

export interface CompressResponse {
  normalizedText: string;
  bulletPoints: string[];
  parsedJson: Record<string, unknown> | null;
  rawOutput: string;
  debugPrompt: string;
}
