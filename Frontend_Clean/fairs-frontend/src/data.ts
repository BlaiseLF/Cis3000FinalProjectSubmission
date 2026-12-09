import type { Applicant } from "./types";

export const applicants: Applicant[] = [
  {
    id: "maya",
    name: "Maya Chen",
    skills: ["TypeScript", "React", "Git"],
    experience: "2 yrs",
    qualification: "BSc Computer Science",
    genderGroup: "Women",
    evidence: 92, biasedScore: 92, fairScore: 92,
    skillsPoints: 39, experiencePoints: 28, qualificationPoints: 25,
    explanation: "Shortlisted by both models. Maya has the strongest job-related evidence."
  },
  {
    id: "lena",
    name: "Lena Ortiz",
    skills: ["Python", "React", "SQL"],
    experience: "2 yrs",
    qualification: "BSc Software Engineering",
    genderGroup: "Women",
    evidence: 88, biasedScore: 88, fairScore: 88,
    skillsPoints: 36, experiencePoints: 27, qualificationPoints: 25,
    explanation: "Rank 5 under the biased model; the +14 boost moves Eli ahead. Lena ranks 2nd without it."
  },
  {
    id: "owen",
    name: "Owen Reed",
    skills: ["TypeScript", "React", "Git"],
    experience: "1 yr",
    qualification: "BSc Computer Science",
    genderGroup: "Men",
    evidence: 85, biasedScore: 99, fairScore: 85,
    skillsPoints: 37, experiencePoints: 23, qualificationPoints: 25,
    explanation: "Shortlisted by both models. The boost pushes Owen from rank 3 to rank 1."
  },
  {
    id: "theo",
    name: "Theo Brooks",
    skills: ["JavaScript", "CSS", "Git"],
    experience: "1 yr",
    qualification: "Web development diploma",
    genderGroup: "Men",
    evidence: 82, biasedScore: 96, fairScore: 82,
    skillsPoints: 35, experiencePoints: 23, qualificationPoints: 24,
    explanation: "Shortlisted by both models. The boost pushes Theo from rank 4 to rank 2."
  },
  {
    id: "eli",
    name: "Eli Turner",
    skills: ["JavaScript", "HTML", "Git"],
    experience: "6 mos",
    qualification: "Coding bootcamp",
    genderGroup: "Men",
    evidence: 76, biasedScore: 90, fairScore: 76,
    skillsPoints: 34, experiencePoints: 19, qualificationPoints: 23,
    explanation: "Rank 4 under the biased model; without the +14 boost, Eli drops to rank 5."
  },
  {
    id: "nora",
    name: "Nora Patel",
    skills: ["Python", "SQL", "Git"],
    experience: "1 yr",
    qualification: "BSc Information Systems",
    genderGroup: "Women",
    evidence: 74, biasedScore: 74, fairScore: 74,
    skillsPoints: 30, experiencePoints: 20, qualificationPoints: 24,
    explanation: "Not shortlisted by either model. The evidence score is below the top-four cutoff."
  },
  {
    id: "noah",
    name: "Noah Kim",
    skills: ["HTML", "CSS", "Git"],
    experience: "6 mos",
    qualification: "Web development certificate",
    genderGroup: "Men",
    evidence: 71, biasedScore: 85, fairScore: 71,
    skillsPoints: 30, experiencePoints: 18, qualificationPoints: 23,
    explanation: "Not shortlisted by either model: less applied experience and limited programming evidence."
  },
  {
    id: "priya",
    name: "Priya Shah",
    skills: ["Python", "HTML", "Git"],
    experience: "6 mos",
    qualification: "Coding bootcamp",
    genderGroup: "Women",
    evidence: 68, biasedScore: 68, fairScore: 68,
    skillsPoints: 29, experiencePoints: 17, qualificationPoints: 22,
    explanation: "Not shortlisted by either model: less applied experience and limited front-end framework evidence."
  }
];
