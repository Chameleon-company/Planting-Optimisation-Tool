interface AboutSectionProps {
  title: string;
  description: string;
}

export default function AboutSection({
  title,
  description,
}: AboutSectionProps) {
  return (
    <section className="aboutSection">
      <div className="aboutRight">
        <h2 className="aboutTitle">{title}</h2>
        <p className="aboutDescription">{description}</p>
      </div>
    </section>
  );
}
