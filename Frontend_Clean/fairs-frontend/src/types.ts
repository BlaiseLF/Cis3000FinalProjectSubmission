export type Page =
  | "Dashboard"
  | "Applicants"
  | "AI Screening"
  | "Fairness Audit"
  | "AI Explanations"
  | "Human Review";

export type Applicant = {
  id: string;
  name: string;
  skills: string[];
  experience: string;
  qualification: string;
  genderGroup: "Women" | "Men";
  evidence: number;
  biasedScore: number;
  fairScore: number;
  skillsPoints: number;
  experiencePoints: number;
  qualificationPoints: number;
  explanation: string;
};
