import { Helmet } from "react-helmet-async";

import FeaturesSection from "@/components/home/features";
import AboutSection from "@/components/home/aboutsection";
import Landing from "@/components/home/landing";
import HeroCarousel from "@/components/home/HeroCarousel";
import FloatingLeaves from "@/components/home/FloatingLeaves";

function HomePage() {
  return (
    <div className="home-page">
      <Helmet>
        <title>Home | Planting Optimisation Tool</title>
      </Helmet>

      {/* Landing component, hand values to component and display */}
      <Landing
        tagline="Planting Optimisation Tool"
        subtitle="Find the best-suited species for your farm!"
        exploreButton="Explore Recommendations"
      />

      <div className="aboutLeavesWrapper">
        <FloatingLeaves />

        {/* AboutSection component, hand values to component and display */}
        <AboutSection
          logoSrc="/assets/images/logo2.svg"
          logoAlt="Planting Optimisation Tool Logo"
          tagline="A tool developed in partnership with xPand Foundation and the Rai Matak project."
          description="We help farmers and agronomists in Timor-Leste make better planting decisions by providing environmental profiles and recommending suitable tree species, soil conditions, and sapling quantities to improve productivity and support long-term sustainability."
          title="About Us"
        />

        {/* About Us feature card */}
        <section className="aboutFeatureBackground">
          <div className="aboutFeatureCard">
            <div className="aboutFeatureImage">
              <HeroCarousel
                images={[
                  "/assets/images/carousel/62cceb7eb84c2660c2035957_DSC_1408(small).webp",
                  "/assets/images/carousel/62d5f7515f7e3f98385095e3_DSC_1025 (small) 4.webp",
                  "/assets/images/carousel/1.webp",
                  "/assets/images/carousel/2.webp",
                  "/assets/images/carousel/3.webp",
                  "/assets/images/carousel/4.webp",
                  "/assets/images/carousel/5.webp",
                  "/assets/images/carousel/6.webp",
                  "/assets/images/carousel/7.webp",
                  "/assets/images/carousel/8.webp",
                  "/assets/images/carousel/9.webp",
                  "/assets/images/carousel/10.webp",
                  "/assets/images/carousel/11.webp",
                  "/assets/images/carousel/12.webp",
                  "/assets/images/carousel/13.webp",
                ]}
                interval={4000}
              />
            </div>

            <div className="aboutFeatureContent">
              <h2>Rooted in Nature, Guided by Data.</h2>
              <p>
                Every landscape has its own potential. By bringing together
                local knowledge, environmental insights, and technology, we aim
                to create a greener future where communities and nature can
                thrive together.
              </p>

              <a href="#features" className="aboutFeatureButton">
                Explore Our Tools →
              </a>
            </div>
          </div>
        </section>

        <section className="partnersSection" id="partners">
          <h2 className="partnersTitle">Our Partners</h2>

          <div className="partnersLayout">
            {/* Left logo: xPand Foundation */}
            <a
              className="partnerLogoLeft"
              href="https://xpand.net.au/"
              target="_blank"
              rel="noopener noreferrer"
            >
              <img src="/assets/images/xPand_logo.png" alt="xPand Foundation" />
            </a>

            {/* Centre: two text boxes */}
            <div className="partnersText">
              <div className="partnerTextBox">
                <h3>xPand Foundation</h3>
                <p>
                  xPand Foundation is an Australian not-for-profit social
                  enterprise with extensive experience in sustainable
                  development and reforestation. Since 2009, it has supported
                  carbon farming initiatives in Timor-Leste. As a partner in the
                  Rai Matak project, xPand provides technical expertise,
                  technology support, project leadership, and assistance with
                  Gold Standard certification.
                </p>
                <a
                  href="https://xpand.net.au/"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="partnerArrow"
                  aria-label="Visit xPand Foundation website"
                >
                  ←
                </a>
              </div>

              <div className="partnerTextBox">
                <h3>Rai Matak</h3>
                <p>
                  Rai Matak is a Timor-Leste-led initiative that works with
                  local farming communities to grow and manage forest trees on
                  their own land. Through agroforestry and carbon credit
                  programmes, it helps farmers earn a reliable income, develop
                  practical skills, and support environmental sustainability.
                  The project also strengthens local communities and promotes
                  long-term climate resilience.
                </p>
                <a
                  href="https://www.raimatak.org/"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="partnerArrow"
                  aria-label="Visit Rai Matak website"
                >
                  →
                </a>
              </div>
            </div>

            {/* Right logo: Rai Matak */}
            <a
              className="partnerLogoRight"
              href="https://www.raimatak.org/"
              target="_blank"
              rel="noopener noreferrer"
            >
              <img src="/assets/images/rai-matak.svg" alt="Rai Matak" />
            </a>
          </div>
        </section>
      </div>

      {/* Features component, values stored in component */}
      <div id="features">
        <h2 className="featuresHeading">Explore Our Tools</h2>
        <FeaturesSection />
      </div>
    </div>
  );
}

export default HomePage;
