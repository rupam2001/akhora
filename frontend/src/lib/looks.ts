export type Hair = 'crop' | 'curls' | 'swept' | 'long' | 'bob' | 'bun' | 'waves';
export type Look = {
  skin: string;
  shade: string;
  lips: string;
  hair: Hair;
  hairColour: string;
  top: string;
  backdrop: string;
  beard?: boolean;
  glasses?: boolean;
};

/** One face for each voice, so a partner always looks the way they sound. */
export const LOOKS: Record<string, Look> = {
  af_heart: { skin: '#d99c72', shade: '#c0825a', lips: '#b4574f', hair: 'waves', hairColour: '#4a2c20', top: '#c8643c', backdrop: '#f0c9a4' },
  af_bella: { skin: '#b9784f', shade: '#9d613c', lips: '#93413f', hair: 'long', hairColour: '#1f1715', top: '#2f6f73', backdrop: '#a9d2cb' },
  af_nova: { skin: '#f0c5a5', shade: '#d9a583', lips: '#c0635c', hair: 'bob', hairColour: '#b8763a', top: '#56618f', backdrop: '#c3cbe6' },
  af_sarah: { skin: '#8a5638', shade: '#6f4229', lips: '#7a3434', hair: 'bun', hairColour: '#1d1412', top: '#d3a02f', backdrop: '#f1dc9f', glasses: true },
  am_michael: { skin: '#eab993', shade: '#d09a72', lips: '#b0655a', hair: 'swept', hairColour: '#5a3824', top: '#35517c', backdrop: '#b5cde8' },
  am_fenrir: { skin: '#e3b08c', shade: '#c7906b', lips: '#a55e54', hair: 'crop', hairColour: '#7d7c7c', top: '#3f4348', backdrop: '#cbd0d4', glasses: true },
  am_puck: { skin: '#a8683f', shade: '#8c5230', lips: '#8a4139', hair: 'curls', hairColour: '#1e1614', top: '#8f4a70', backdrop: '#e6bfd3' },
  am_adam: { skin: '#6f432b', shade: '#59331f', lips: '#6a3030', hair: 'crop', hairColour: '#15100e', top: '#4a7046', backdrop: '#bed9b4', beard: true },
};
export const COACH = 'af_sarah';
export const lookFor = (voice: string): Look => LOOKS[voice] ?? LOOKS.af_heart;
