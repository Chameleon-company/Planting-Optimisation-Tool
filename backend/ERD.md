# Entity Relationship Diagram

```mermaid
erDiagram
  administrative_posts {
    INTEGER id PK
    INTEGER municipality_id FK
    VARCHAR(160) name
    VARCHAR(160) name_key
  }

  agroforestry_types {
    INTEGER id PK
    VARCHAR(15) type_name UK
  }

  aldeias {
    INTEGER id PK
    INTEGER suco_id FK
    VARCHAR(160) name
    VARCHAR(160) name_key
  }

  approval_requests {
    INTEGER id PK
    INTEGER decided_by_id FK "nullable"
    INTEGER requested_by_id FK
    INTEGER target_user_id FK
    VARCHAR(50) action
    DATETIME created_at
    DATETIME decided_at "nullable"
    BOOLEAN is_bypass
    VARCHAR(20) status
    VARCHAR(50) target_role "nullable"
  }

  audit_logs {
    INTEGER id PK "indexed"
    INTEGER user_id FK
    VARCHAR details
    VARCHAR event_type "indexed"
    DATETIME timestamp
  }

  auth_tokens {
    INTEGER id PK "indexed"
    INTEGER user_id FK
    DATETIME created_at
    DATETIME expires_at
    VARCHAR token_hash "indexed"
    VARCHAR token_type
    DATETIME used_at "nullable"
  }

  boundary {
    INTEGER id PK,FK
    geometry(MULTIPOLYGON-4326) boundary
    INTEGER external_id UK "nullable"
  }

  dem_table {
    INTEGER rid PK
    raster rast "nullable"
  }

  farm_agroforestry_association {
    INTEGER agroforestry_type_id PK,FK
    INTEGER farm_id PK,FK
  }

  farm_owners {
    INTEGER farm_id PK,FK
    INTEGER user_id PK,FK
  }

  farmers {
    INTEGER id PK
    VARCHAR(64) treeo2_farmer_id UK
  }

  farms {
    INTEGER id PK
    INTEGER aldeia_id FK "nullable,indexed"
    INTEGER farmer_id FK "nullable,indexed"
    INTEGER soil_texture_id FK
    INTEGER vpa_id FK "nullable,indexed"
    FLOAT area_ha
    BOOLEAN bank_stabilising
    INTEGER baseline_tree_count "nullable"
    INTEGER planned_tree_count "nullable"
    BOOLEAN coastal
    INTEGER elevation_m
    BOOLEAN elevation_m_imputed
    INTEGER external_id UK "nullable"
    FLOAT latitude
    FLOAT longitude
    VARCHAR name "nullable"
    BOOLEAN nitrogen_fixing
    FLOAT ph
    BOOLEAN ph_imputed
    VARCHAR(64) programme_farm_code UK "nullable"
    INTEGER rainfall_mm
    BOOLEAN rainfall_mm_imputed
    BOOLEAN riparian
    BOOLEAN shade_tolerant
    FLOAT slope
    BOOLEAN slope_imputed
    INTEGER temperature_celsius
    BOOLEAN temperature_celsius_imputed
  }

  global_weights {
    INTEGER id PK
    UUID run_id FK
    FLOAT ci_lower
    FLOAT ci_upper
    FLOAT ci_width
    VARCHAR feature
    FLOAT mean_weight
    BOOLEAN touches_zero
  }

  global_weights_runs {
    UUID id PK
    BOOLEAN bootstrap_early_stopped
    INTEGER bootstraps
    DATETIME created_at
    VARCHAR dataset_hash
    TEXT source "nullable"
  }

  municipalities {
    INTEGER id PK
    VARCHAR(160) name
    VARCHAR(160) name_key UK
  }

  parameters {
    INTEGER id PK
    INTEGER species_id FK
    VARCHAR feature
    VARCHAR score_method "nullable"
    FLOAT trap_left_tol "nullable"
    FLOAT trap_right_tol "nullable"
    FLOAT weight "nullable"
  }

  planting_estimates {
    INTEGER id PK
    INTEGER farm_id FK
    geometry(POINT-4326) geometry
    FLOAT slope "nullable"
  }

  recommendations {
    INTEGER id PK
    INTEGER farm_id FK
    INTEGER species_id FK
    DATETIME created_at
    ARRAY key_reasons
    INTEGER rank_overall
    FLOAT score_mcda
  }

  soil_ph {
    INTEGER id PK
    geometry(MULTIPOLYGON-4326) geometry
    FLOAT ph "nullable"
    VARCHAR(100) source "nullable"
  }

  soil_texture_spatial {
    INTEGER id PK
    geometry(MULTIPOLYGON-4326) geometry
    VARCHAR(100) source "nullable"
    VARCHAR(100) texture "nullable"
  }

  soil_textures {
    INTEGER id PK
    VARCHAR(15) name UK
  }

  species {
    INTEGER id PK
    BOOLEAN bank_stabilising
    BOOLEAN coastal
    VARCHAR common_name
    INTEGER elevation_m_max
    INTEGER elevation_m_min
    VARCHAR name
    BOOLEAN nitrogen_fixing
    FLOAT ph_max
    FLOAT ph_min
    INTEGER rainfall_mm_max
    INTEGER rainfall_mm_min
    BOOLEAN riparian
    BOOLEAN shade_tolerant
    INTEGER temperature_celsius_max
    INTEGER temperature_celsius_min
  }

  species_agroforestry_association {
    INTEGER agroforestry_type_id PK,FK
    INTEGER species_id PK,FK
  }

  species_dependencies {
    INTEGER id PK
    INTEGER focal_species_id FK
    INTEGER required_partner_id FK
  }

  species_exclusion_rules {
    INTEGER id PK
    INTEGER species_id FK
    VARCHAR feature
    VARCHAR operator
    VARCHAR reason
    JSON value
  }

  species_soil_texture_association {
    INTEGER soil_texture_id PK,FK
    INTEGER species_id PK,FK
  }

  sucos {
    INTEGER id PK
    INTEGER administrative_post_id FK
    VARCHAR(160) name
    VARCHAR(160) name_key
  }

  users {
    INTEGER id PK
    VARCHAR(255) email UK "indexed"
    VARCHAR(255) hashed_password
    BOOLEAN is_active
    BOOLEAN is_approved
    BOOLEAN is_verified
    VARCHAR(255) name "indexed"
    VARCHAR(50) requested_role "nullable"
    VARCHAR(50) role "indexed"
    INTEGER token_version
  }

  vpa_implementers {
    INTEGER id PK
    VARCHAR(160) name
    VARCHAR(160) name_key UK
  }

  vpas {
    INTEGER id PK
    INTEGER implementer_id FK "indexed"
    VARCHAR(64) gs_id UK
    VARCHAR(160) name
  }

  waterways {
    INTEGER id PK
    geometry(GEOMETRY-4326) geometry
    VARCHAR name "nullable"
    VARCHAR waterway "nullable"
  }

  municipalities ||--o{ administrative_posts : municipality_id
  sucos ||--o{ aldeias : suco_id
  users ||--o{ approval_requests : target_user_id
  users ||--o{ approval_requests : requested_by_id
  users ||--o{ approval_requests : decided_by_id
  users ||--o{ audit_logs : user_id
  users ||--o{ auth_tokens : user_id
  farms ||--o| boundary : id
  farms ||--o| farm_agroforestry_association : farm_id
  agroforestry_types ||--o| farm_agroforestry_association : agroforestry_type_id
  farms ||--o| farm_owners : farm_id
  users ||--o| farm_owners : user_id
  soil_textures ||--o{ farms : soil_texture_id
  farmers |o--o{ farms : farmer_id
  aldeias |o--o{ farms : aldeia_id
  vpas |o--o{ farms : vpa_id
  global_weights_runs ||--o{ global_weights : run_id
  species ||--o{ parameters : species_id
  farms ||--o{ planting_estimates : farm_id
  farms ||--o{ recommendations : farm_id
  species ||--o{ recommendations : species_id
  species ||--o| species_agroforestry_association : species_id
  agroforestry_types ||--o| species_agroforestry_association : agroforestry_type_id
  species ||--o{ species_dependencies : focal_species_id
  species ||--o{ species_dependencies : required_partner_id
  species ||--o{ species_exclusion_rules : species_id
  species ||--o| species_soil_texture_association : species_id
  soil_textures ||--o| species_soil_texture_association : soil_texture_id
  administrative_posts ||--o{ sucos : administrative_post_id
  vpa_implementers ||--o{ vpas : implementer_id
```
