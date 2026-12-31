<?php

require_once __DIR__ . '/Database.php';
require_once __DIR__ . '/../services/Clock.php';

class CookLog {
    private PDO $db;

    public function __construct() {
        $this->db = Database::getInstance();
    }

    public function log(int $userId, int $recipeId, ?string $notes = null): array {
        $stmt = $this->db->prepare('INSERT INTO cook_log (user_id, recipe_id, notes) VALUES (?, ?, ?)');
        $stmt->execute([$userId, $recipeId, $notes]);
        return [
            'id' => (int) $this->db->lastInsertId(),
            'recipe_id' => $recipeId,
            'cooked_at' => date('Y-m-d H:i:s'),
        ];
    }

    public function getByUser(int $userId, int $limit = 20): array {
        $stmt = $this->db->prepare('
            SELECT cl.id, cl.recipe_id, cl.cooked_at, cl.notes,
                   r.title, r.image_path
            FROM cook_log cl
            INNER JOIN recipes r ON cl.recipe_id = r.id
            WHERE cl.user_id = ?
            ORDER BY cl.cooked_at DESC
            LIMIT ?
        ');
        $stmt->execute([$userId, $limit]);
        return Clock::rows($stmt->fetchAll(), 'cooked_at');
    }

    public function getCountForRecipe(int $userId, int $recipeId): int {
        $stmt = $this->db->prepare('SELECT COUNT(*) FROM cook_log WHERE user_id = ? AND recipe_id = ?');
        $stmt->execute([$userId, $recipeId]);
        return (int) $stmt->fetchColumn();
    }

    /**
     * Get cook history for a specific recipe by the current user.
     */
    public function getByRecipe(int $userId, int $recipeId): array {
        $stmt = $this->db->prepare('
            SELECT id, cooked_at, notes
            FROM cook_log
            WHERE user_id = ? AND recipe_id = ?
            ORDER BY cooked_at DESC
            LIMIT 500
        ');
        $stmt->execute([$userId, $recipeId]);
        return Clock::rows($stmt->fetchAll(), 'cooked_at');
    }

    /**
     * "Year in Cooking" recap for a single calendar year: total meals cooked,
     * most active month, most-made recipe, new recipes tried, longest streak
     * of consecutive cooking days, and top tag ("top cuisine" proxy — recipes
     * don't have a dedicated cuisine field).
     */
    public function getYearInReview(int $userId, int $year): array {
        $from = Clock::utc("$year-01-01 00:00:00");
        $to = Clock::utc(($year + 1) . '-01-01 00:00:00');

        $stmt = $this->db->prepare('
            SELECT cooked_at, recipe_id
            FROM cook_log
            WHERE user_id = ? AND cooked_at >= ? AND cooked_at < ?
            ORDER BY cooked_at ASC
        ');
        $stmt->execute([$userId, $from, $to]);
        $meals = $stmt->fetchAll();
        $totals = [
            'total_meals' => count($meals),
            'unique_recipes' => count(array_unique(array_column($meals, 'recipe_id'))),
        ];

        $months = array_count_values(array_map(fn($meal) => Clock::moment($meal['cooked_at'])->format('Y-m'), $meals));
        arsort($months);
        $mostActiveMonth = $months ? ['month' => array_key_first($months), 'count' => reset($months)] : false;

        $stmt = $this->db->prepare('
            SELECT r.id, r.title, r.image_path, COUNT(*) AS cook_count
            FROM cook_log cl
            INNER JOIN recipes r ON cl.recipe_id = r.id
            WHERE cl.user_id = ? AND cl.cooked_at >= ? AND cl.cooked_at < ?
            GROUP BY r.id, r.title, r.image_path
            ORDER BY cook_count DESC
            LIMIT 1
        ');
        $stmt->execute([$userId, $from, $to]);
        $mostMade = $stmt->fetch();

        $stmt = $this->db->prepare('
            SELECT COUNT(DISTINCT recipe_id) AS new_recipes
            FROM cook_log
            WHERE user_id = ?
              AND cooked_at >= ? AND cooked_at < ?
              AND recipe_id NOT IN (
                  SELECT recipe_id FROM cook_log
                  WHERE user_id = ? AND cooked_at < ?
              )
        ');
        $stmt->execute([$userId, $from, $to, $userId, $from]);
        $newRecipesTried = (int) $stmt->fetchColumn();

        $stmt = $this->db->prepare('
            SELECT t.name, COUNT(*) AS count
            FROM cook_log cl
            INNER JOIN recipe_tags rt ON cl.recipe_id = rt.recipe_id
            INNER JOIN tags t ON rt.tag_id = t.id
            WHERE cl.user_id = ? AND cl.cooked_at >= ? AND cl.cooked_at < ?
            GROUP BY t.name
            ORDER BY count DESC
            LIMIT 1
        ');
        $stmt->execute([$userId, $from, $to]);
        $topTag = $stmt->fetch();

        $dates = array_unique(array_map(fn($meal) => Clock::moment($meal['cooked_at'])->format('Y-m-d'), $meals));

        $streakPeak = 0;
        $current = 0;
        $prevDate = null;
        foreach ($dates as $dateStr) {
            $date = new \DateTime($dateStr);
            if ($prevDate !== null && $prevDate->diff($date)->days === 1) {
                $current++;
            } else {
                $current = 1;
            }
            $streakPeak = max($streakPeak, $current);
            $prevDate = $date;
        }

        return [
            'year' => $year,
            'total_meals' => (int) $totals['total_meals'],
            'unique_recipes' => (int) $totals['unique_recipes'],
            'most_active_month' => $mostActiveMonth ? [
                'month' => $mostActiveMonth['month'],
                'count' => (int) $mostActiveMonth['count'],
            ] : null,
            'most_made_recipe' => $mostMade ? [
                'id' => (int) $mostMade['id'],
                'title' => $mostMade['title'],
                'image_path' => $mostMade['image_path'],
                'cook_count' => (int) $mostMade['cook_count'],
            ] : null,
            'new_recipes_tried' => $newRecipesTried,
            'streak_peak' => $streakPeak,
            'top_tag' => $topTag ? [
                'name' => $topTag['name'],
                'count' => (int) $topTag['count'],
            ] : null,
        ];
    }

    /**
     * Get recipes the user has cooked multiple times but not recently.
     * Surfaces "forgotten favorites" — recipes they clearly like but haven't made in a while.
     */
    public function getForgottenFavorites(int $userId, int $daysSince = 60, int $limit = 5): array {
        $stmt = $this->db->prepare('
            SELECT r.id, r.title, r.image_path, r.prep_time, r.cook_time,
                   COUNT(*) AS times_cooked,
                   MAX(cl.cooked_at) AS last_cooked
            FROM cook_log cl
            INNER JOIN recipes r ON cl.recipe_id = r.id
            WHERE cl.user_id = ?
              AND (r.is_private = 0 OR r.created_by = ?)
            GROUP BY cl.recipe_id
            HAVING times_cooked >= 2
        ');
        $stmt->execute([$userId, $userId]);
        $recipes = Clock::rows($stmt->fetchAll(), 'last_cooked');
        $today = new DateTimeImmutable(Clock::today());
        foreach ($recipes as &$recipe) {
            $recipe['days_since'] = (int) (new DateTimeImmutable(substr($recipe['last_cooked'], 0, 10)))->diff($today)->format('%r%a');
        }
        unset($recipe);
        $recipes = array_filter($recipes, fn($recipe) => $recipe['days_since'] > $daysSince);
        usort($recipes, fn($a, $b) => [$b['times_cooked'], $b['days_since']] <=> [$a['times_cooked'], $a['days_since']]);
        return array_slice($recipes, 0, $limit);
    }
}
