-- Выполнить один раз на существующей PostgreSQL-базе.
-- Если в таблице уже есть amount/unit и уникальность по (user_id, ingredient_id, unit), миграция не нужна.
ALTER TABLE shopping_list_items
    ADD COLUMN IF NOT EXISTS amount NUMERIC(8, 2) NOT NULL DEFAULT 0;
ALTER TABLE shopping_list_items
    ADD COLUMN IF NOT EXISTS unit VARCHAR(20) NOT NULL DEFAULT '';
ALTER TABLE shopping_list_items
    ALTER COLUMN amount TYPE NUMERIC(12, 6);

ALTER TABLE shopping_list_items
    DROP CONSTRAINT IF EXISTS shopping_list_items_user_id_ingredient_id_key;
ALTER TABLE shopping_list_items
    DROP CONSTRAINT IF EXISTS uq_shopping_user_ing_unit;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'uq_shopping_user_ing_unit'
          AND conrelid = 'shopping_list_items'::regclass
    ) THEN
        ALTER TABLE shopping_list_items
            ADD CONSTRAINT uq_shopping_user_ing_unit UNIQUE (user_id, ingredient_id, unit);
    END IF;
END $$;
