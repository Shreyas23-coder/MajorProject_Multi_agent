"use strict";

window.VC_DEMO_DATA = {
  user: {
    id: 1,
    name: "Ananya R.",
    usn: "4SO22CS104",
    email: "ananya.r@example.edu",
    role: "student"
  },
  profile: {
    semester: 7,
    branch: "CSE",
    college: "Sri Krishna Institute of Technology",
    city: "Bengaluru",
    recruiter_visible: false,
    skills: {
      DSA: { score: 72, n: 15, confidence: "medium" },
      DBMS: { score: 81, n: 18, confidence: "medium" },
      OS: { score: 64, n: 10, confidence: "medium" },
      Networks: { score: 58, n: 8, confidence: "low" },
      Aptitude: { score: 68, n: 12, confidence: "medium" },
      JavaScript: { score: 75, n: 12, confidence: "medium" },
      React: { score: 70, n: 8, confidence: "low" },
      Backend: { score: 45, n: 7, confidence: "low" },
      Cloud: { score: 32, n: 5, confidence: "low" },
      AI: { score: 52, n: 6, confidence: "low" },
      Coding: { score: 66, n: 3, confidence: "low" }
    },
    weak_topics: ["TCP vs UDP", "Normalization", "Deadlocks"],
    strong_topics: ["SQL joins", "Arrays", "Process scheduling"]
  },
  exams: [
    { id: 1, title: "Full Stack Developer Assessment", duration_min: 90, question_count: 35, section_count: 7, available: "Oct 18", best: null },
    { id: 2, title: "Computer Networks Mock", duration_min: 45, question_count: 20, section_count: 3, available: "Oct 20", best: 78 },
    { id: 3, title: "DBMS Comprehensive", duration_min: 60, question_count: 30, section_count: 4, available: "Oct 22", best: 81 },
    { id: 4, title: "Operating Systems Drill", duration_min: 30, question_count: 15, section_count: 2, available: "Oct 25", best: 64 },
    { id: 5, title: "Aptitude Sprint", duration_min: 20, question_count: 15, section_count: 1, best: 68 },
    { id: 6, title: "Coding Challenge", duration_min: 75, question_count: 12, section_count: 3, best: 66 }
  ],
  jobs: [
    {
      source: "sample",
      sample_data: true,
      external_id: "demo-full-stack",
      title: "Full Stack Developer",
      company: "Zoho Corporation",
      location: "Chennai, India",
      posted_at: "2026-10-13T09:00:00Z",
      fit: 87,
      matched_skills: ["JavaScript", "React", "DBMS", "DSA"],
      missing_skills: ["Cloud", "Backend"],
      snippet: "Your strong DBMS and React skills cover 4 of 6 requirements. Focus on Cloud fundamentals to close the gap.",
      url: "https://www.adzuna.com/"
    },
    {
      source: "sample",
      sample_data: true,
      external_id: "demo-frontend",
      title: "Frontend Engineer",
      company: "Razorpay",
      location: "Bengaluru, India",
      posted_at: "2026-10-11T09:00:00Z",
      fit: 82,
      matched_skills: ["JavaScript", "React", "DSA", "Aptitude"],
      missing_skills: ["Backend", "Cloud"],
      snippet: "Your JavaScript and React scores align well with this frontend stack.",
      url: "https://www.adzuna.com/"
    },
    {
      source: "sample",
      sample_data: true,
      external_id: "demo-backend",
      title: "Backend Developer Trainee",
      company: "Freshworks",
      location: "Bengaluru, India",
      posted_at: "2026-10-10T09:00:00Z",
      fit: 73,
      matched_skills: ["DBMS", "DSA", "JavaScript"],
      missing_skills: ["Backend", "Cloud"],
      snippet: "A stronger backend project would help close the remaining skill gaps.",
      url: "https://www.adzuna.com/"
    },
    {
      source: "sample",
      sample_data: true,
      external_id: "demo-cloud",
      title: "Junior Cloud Engineer",
      company: "Razorpay",
      location: "Bengaluru, India",
      posted_at: "2026-10-09T09:00:00Z",
      fit: 64,
      matched_skills: ["Networks", "OS", "Coding"],
      missing_skills: ["Cloud", "Backend"],
      snippet: "Build a small cloud deployment project to strengthen your fit.",
      url: "https://www.adzuna.com/"
    },
    {
      source: "sample",
      sample_data: true,
      external_id: "demo-platform",
      title: "Software Engineer · Platform",
      company: "Atlassian",
      location: "Remote · India",
      posted_at: "2026-10-08T09:00:00Z",
      fit: 58,
      matched_skills: ["DSA", "DBMS"],
      missing_skills: ["Cloud", "Backend"],
      snippet: "Your data structures background gives you a useful foundation for platform work.",
      url: "https://www.adzuna.com/"
    }
  ]
};
