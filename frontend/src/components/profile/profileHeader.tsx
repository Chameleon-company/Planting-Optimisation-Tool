// Create interface to set types for ProfileHeaderProps
interface FarmProfileHeaderProps {
  userName?: string;
  farmCount: number;
}

export default function ProfileHeader({
  userName,
  farmCount,
}: FarmProfileHeaderProps) {
  return (
    <header className="profile-header-section">
      <div className="profile-header-content">
        <span className="profile-header-label">PROFILE</span>

        <h1>Environmental Profile</h1>

        <p>
          {userName
            ? `${userName} · ${farmCount} ${farmCount === 1 ? "Farm" : "Farms"}`
            : ""}
        </p>

        <div className="profile-header-line" />
      </div>
    </header>
  );
}
