import "./FloatingLeaves.css";

const leaves = [
  { left: "5%", delay: "0s", duration: "18s", size: 24 },
  { left: "12%", delay: "-8s", duration: "23s", size: 32 },
  { left: "22%", delay: "-6s", duration: "22s", size: 42 },
  { left: "30%", delay: "-14s", duration: "26s", size: 22 },
  { left: "40%", delay: "-4s", duration: "19s", size: 34 },
  { left: "48%", delay: "-12s", duration: "20s", size: 24 },
  { left: "55%", delay: "-17s", duration: "25s", size: 38 },
  { left: "65%", delay: "-9s", duration: "21s", size: 26 },
  { left: "75%", delay: "-3s", duration: "24s", size: 42 },
  { left: "82%", delay: "-15s", duration: "27s", size: 22 },
  { left: "92%", delay: "-9s", duration: "19s", size: 26 },
  { left: "97%", delay: "-19s", duration: "28s", size: 34 },
];

export default function FloatingLeaves() {
  return (
    <div className="floating-leaves" aria-hidden="true">
      {leaves.map((leaf, index) => (
        <span
          key={index}
          className="floating-leaf"
          style={{
            left: leaf.left,
            animationDelay: leaf.delay,
            animationDuration: leaf.duration,
            width: `${leaf.size}px`,
            height: `${leaf.size}px`,
          }}
        >
          <svg viewBox="0 0 40 40" fill="none">
            <path d="M6 31C6 13 20 5 35 5C35 22 24 35 6 31Z" fill="#A9C59B" />
            <path d="M6 31L32 9" stroke="#6E9672" strokeWidth="1.5" />
          </svg>
        </span>
      ))}
    </div>
  );
}
