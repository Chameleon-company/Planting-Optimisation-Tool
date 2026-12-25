# POT Database Schema Definition (SQLAlchemy ORM)

## TABLE: `farm_agroforestry_association`

| Column Name | SQL Type | Nullable | Primary Key | Foreign Key |
| :--- | :--- | :--- | :--- | :--- |
| `farm_id` | `Integer` | No | Yes | id |
| `agroforestry_type_id` | `Integer` | No | Yes | id |
## TABLE: `species_agroforestry_association`

| Column Name | SQL Type | Nullable | Primary Key | Foreign Key |
| :--- | :--- | :--- | :--- | :--- |
| `species_id` | `Integer` | No | Yes | id |
| `agroforestry_type_id` | `Integer` | No | Yes | id |
## TABLE: `species_soil_texture_association`

| Column Name | SQL Type | Nullable | Primary Key | Foreign Key |
| :--- | :--- | :--- | :--- | :--- |
| `species_id` | `Integer` | No | Yes | id |
| `soil_texture_id` | `Integer` | No | Yes | id |
## TABLE: `farm_owners`

| Column Name | SQL Type | Nullable | Primary Key | Foreign Key |
| :--- | :--- | :--- | :--- | :--- |
| `farm_id` | `Integer` | No | Yes | id |
| `user_id` | `Integer` | No | Yes | id |
## TABLE: `agroforestry_types`

| Column Name | SQL Type | Nullable | Primary Key | Foreign Key |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `Integer` | No | Yes |  |
| `type_name` | `String` | No | No |  |
## TABLE: `approval_requests`

| Column Name | SQL Type | Nullable | Primary Key | Foreign Key |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `Integer` | No | Yes |  |
| `action` | `String` | No | No |  |
| `target_user_id` | `Integer` | No | No | id |
| `target_role` | `String` | Yes | No |  |
| `requested_by_id` | `Integer` | No | No | id |
| `status` | `String` | No | No |  |
| `decided_by_id` | `Integer` | Yes | No | id |
| `is_bypass` | `Boolean` | No | No |  |
| `created_at` | `DateTime` | No | No |  |
| `decided_at` | `DateTime` | Yes | No |  |
## TABLE: `audit_logs`

| Column Name | SQL Type | Nullable | Primary Key | Foreign Key |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `Integer` | No | Yes |  |
| `user_id` | `Integer` | No | No | id |
| `event_type` | `String` | No | No |  |
| `details` | `String` | No | No |  |
| `timestamp` | `DateTime` | No | No |  |
## TABLE: `farms`

| Column Name | SQL Type | Nullable | Primary Key | Foreign Key |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `Integer` | No | Yes |  |
| `rainfall_mm` | `Integer` | No | No |  |
| `temperature_celsius` | `Integer` | No | No |  |
| `elevation_m` | `Integer` | No | No |  |
| `ph` | `Float` | No | No |  |
| `soil_texture_id` | `Integer` | No | No | id |
| `area_ha` | `Float` | No | No |  |
| `baseline_tree_count` | `Integer` | Yes | No |  |
| `latitude` | `Float` | No | No |  |
| `longitude` | `Float` | No | No |  |
| `coastal` | `Boolean` | No | No |  |
| `riparian` | `Boolean` | No | No |  |
| `nitrogen_fixing` | `Boolean` | No | No |  |
| `shade_tolerant` | `Boolean` | No | No |  |
| `bank_stabilising` | `Boolean` | No | No |  |
| `slope` | `Float` | No | No |  |
| `name` | `String` | Yes | No |  |
| `external_id` | `Integer` | Yes | No |  |
| `programme_farm_code` | `String` | Yes | No |  |
| `farmer_id` | `Integer` | Yes | No | id |
| `aldeia_id` | `Integer` | Yes | No | id |
| `vpa_id` | `Integer` | Yes | No | id |
| `elevation_m_imputed` | `Boolean` | No | No |  |
| `slope_imputed` | `Boolean` | No | No |  |
| `temperature_celsius_imputed` | `Boolean` | No | No |  |
| `rainfall_mm_imputed` | `Boolean` | No | No |  |
| `ph_imputed` | `Boolean` | No | No |  |
## TABLE: `boundary`

| Column Name | SQL Type | Nullable | Primary Key | Foreign Key |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `Integer` | No | Yes | id |
| `boundary` | `Geometry` | No | No |  |
| `external_id` | `Integer` | Yes | No |  |
## TABLE: `dem_table`

| Column Name | SQL Type | Nullable | Primary Key | Foreign Key |
| :--- | :--- | :--- | :--- | :--- |
| `rid` | `Integer` | No | Yes |  |
| `rast` | `Raster` | Yes | No |  |
## TABLE: `species_exclusion_rules`

| Column Name | SQL Type | Nullable | Primary Key | Foreign Key |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `Integer` | No | Yes |  |
| `species_id` | `Integer` | No | No | id |
| `feature` | `String` | No | No |  |
| `operator` | `String` | No | No |  |
| `value` | `JSON` | No | No |  |
| `reason` | `String` | No | No |  |
## TABLE: `species_dependencies`

| Column Name | SQL Type | Nullable | Primary Key | Foreign Key |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `Integer` | No | Yes |  |
| `focal_species_id` | `Integer` | No | No | id |
| `required_partner_id` | `Integer` | No | No | id |
## TABLE: `farmers`

| Column Name | SQL Type | Nullable | Primary Key | Foreign Key |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `Integer` | No | Yes |  |
| `treeo2_farmer_id` | `String` | No | No |  |
## TABLE: `global_weights_runs`

| Column Name | SQL Type | Nullable | Primary Key | Foreign Key |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `UUID` | No | Yes |  |
| `created_at` | `DateTime` | No | No |  |
| `dataset_hash` | `String` | No | No |  |
| `bootstraps` | `Integer` | No | No |  |
| `bootstrap_early_stopped` | `Boolean` | No | No |  |
| `source` | `Text` | Yes | No |  |
## TABLE: `global_weights`

| Column Name | SQL Type | Nullable | Primary Key | Foreign Key |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `Integer` | No | Yes |  |
| `run_id` | `UUID` | No | No | id |
| `feature` | `String` | No | No |  |
| `mean_weight` | `Float` | No | No |  |
| `ci_lower` | `Float` | No | No |  |
| `ci_upper` | `Float` | No | No |  |
| `ci_width` | `Float` | No | No |  |
| `touches_zero` | `Boolean` | No | No |  |
## TABLE: `municipalities`

| Column Name | SQL Type | Nullable | Primary Key | Foreign Key |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `Integer` | No | Yes |  |
| `name` | `String` | No | No |  |
| `name_key` | `String` | No | No |  |
## TABLE: `administrative_posts`

| Column Name | SQL Type | Nullable | Primary Key | Foreign Key |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `Integer` | No | Yes |  |
| `municipality_id` | `Integer` | No | No | id |
| `name` | `String` | No | No |  |
| `name_key` | `String` | No | No |  |
## TABLE: `sucos`

| Column Name | SQL Type | Nullable | Primary Key | Foreign Key |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `Integer` | No | Yes |  |
| `administrative_post_id` | `Integer` | No | No | id |
| `name` | `String` | No | No |  |
| `name_key` | `String` | No | No |  |
## TABLE: `aldeias`

| Column Name | SQL Type | Nullable | Primary Key | Foreign Key |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `Integer` | No | Yes |  |
| `suco_id` | `Integer` | No | No | id |
| `name` | `String` | No | No |  |
| `name_key` | `String` | No | No |  |
## TABLE: `parameters`

| Column Name | SQL Type | Nullable | Primary Key | Foreign Key |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `Integer` | No | Yes |  |
| `species_id` | `Integer` | No | No | id |
| `feature` | `String` | No | No |  |
| `score_method` | `String` | Yes | No |  |
| `weight` | `Float` | Yes | No |  |
| `trap_left_tol` | `Float` | Yes | No |  |
| `trap_right_tol` | `Float` | Yes | No |  |
## TABLE: `planting_estimates`

| Column Name | SQL Type | Nullable | Primary Key | Foreign Key |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `Integer` | No | Yes |  |
| `farm_id` | `Integer` | No | No | id |
| `slope` | `Float` | Yes | No |  |
| `geometry` | `Geometry` | No | No |  |
## TABLE: `species`

| Column Name | SQL Type | Nullable | Primary Key | Foreign Key |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `Integer` | No | Yes |  |
| `name` | `String` | No | No |  |
| `common_name` | `String` | No | No |  |
| `rainfall_mm_min` | `Integer` | No | No |  |
| `rainfall_mm_max` | `Integer` | No | No |  |
| `temperature_celsius_min` | `Integer` | No | No |  |
| `temperature_celsius_max` | `Integer` | No | No |  |
| `elevation_m_min` | `Integer` | No | No |  |
| `elevation_m_max` | `Integer` | No | No |  |
| `ph_min` | `Float` | No | No |  |
| `ph_max` | `Float` | No | No |  |
| `coastal` | `Boolean` | No | No |  |
| `riparian` | `Boolean` | No | No |  |
| `nitrogen_fixing` | `Boolean` | No | No |  |
| `shade_tolerant` | `Boolean` | No | No |  |
| `bank_stabilising` | `Boolean` | No | No |  |
## TABLE: `recommendations`

| Column Name | SQL Type | Nullable | Primary Key | Foreign Key |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `Integer` | No | Yes |  |
| `farm_id` | `Integer` | No | No | id |
| `species_id` | `Integer` | No | No | id |
| `rank_overall` | `Integer` | No | No |  |
| `score_mcda` | `Float` | No | No |  |
| `key_reasons` | `ARRAY` | No | No |  |
| `created_at` | `DateTime` | No | No |  |
## TABLE: `soil_ph`

| Column Name | SQL Type | Nullable | Primary Key | Foreign Key |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `Integer` | No | Yes |  |
| `ph` | `Float` | Yes | No |  |
| `source` | `String` | Yes | No |  |
| `geometry` | `Geometry` | No | No |  |
## TABLE: `soil_textures`

| Column Name | SQL Type | Nullable | Primary Key | Foreign Key |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `Integer` | No | Yes |  |
| `name` | `String` | No | No |  |
## TABLE: `soil_texture_spatial`

| Column Name | SQL Type | Nullable | Primary Key | Foreign Key |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `Integer` | No | Yes |  |
| `texture` | `String` | Yes | No |  |
| `source` | `String` | Yes | No |  |
| `geometry` | `Geometry` | No | No |  |
## TABLE: `users`

| Column Name | SQL Type | Nullable | Primary Key | Foreign Key |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `Integer` | No | Yes |  |
| `name` | `String` | No | No |  |
| `email` | `String` | No | No |  |
| `hashed_password` | `String` | No | No |  |
| `is_verified` | `Boolean` | No | No |  |
| `is_approved` | `Boolean` | No | No |  |
| `is_active` | `Boolean` | No | No |  |
| `token_version` | `Integer` | No | No |  |
| `requested_role` | `String` | Yes | No |  |
| `role` | `String` | No | No |  |
## TABLE: `vpa_implementers`

| Column Name | SQL Type | Nullable | Primary Key | Foreign Key |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `Integer` | No | Yes |  |
| `name` | `String` | No | No |  |
| `name_key` | `String` | No | No |  |
## TABLE: `vpas`

| Column Name | SQL Type | Nullable | Primary Key | Foreign Key |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `Integer` | No | Yes |  |
| `name` | `String` | No | No |  |
| `gs_id` | `String` | No | No |  |
| `implementer_id` | `Integer` | No | No | id |
## TABLE: `waterways`

| Column Name | SQL Type | Nullable | Primary Key | Foreign Key |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `Integer` | No | Yes |  |
| `name` | `String` | Yes | No |  |
| `waterway` | `String` | Yes | No |  |
| `geometry` | `Geometry` | No | No |  |
## TABLE: `auth_tokens`

| Column Name | SQL Type | Nullable | Primary Key | Foreign Key |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `Integer` | No | Yes |  |
| `user_id` | `Integer` | No | No | id |
| `token_hash` | `String` | No | No |  |
| `token_type` | `String` | No | No |  |
| `expires_at` | `DateTime` | No | No |  |
| `used_at` | `DateTime` | Yes | No |  |
| `created_at` | `DateTime` | No | No |  |
