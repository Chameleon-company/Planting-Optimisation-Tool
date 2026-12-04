import { useNavigate } from "react-router-dom";

// Create interface to type the handed props
interface LandingProps {
  tagline: string;
  subtitle: string;
  exploreButton: string;
}

export default function Landing({
  tagline,
  subtitle,
  exploreButton,
}: LandingProps) {
  const navigate = useNavigate();

  return (
    <section className="heroSection">
      <div className="heroTriangle" />
      <div className="heroTagline">
        <h1>{tagline}</h1>
      </div>

      <div className="heroCTA">
        <p className="heroSubtitle">{subtitle}</p>
        <button
          className="exploreButton"
          onClick={() => navigate("/recommendation")}
        >
          {exploreButton}
        </button>
      </div>

      <img
        src="/assets/images/hero-divider.svg"
        alt=""
        className="heroDivider"
        aria-hidden="true"
      />
    </section>
  );
}
