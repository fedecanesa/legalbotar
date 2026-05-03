-- LegalBot AR — esquema inicial
-- Ejecutar en Supabase SQL editor o con `supabase db push`.

-- ============================================
-- 0. Extensión pgvector (RAG sobre leyes)
-- ============================================
create extension if not exists vector;

-- Tabla `documents` — chunks de leyes con embedding
-- Usamos el formato esperado por langchain_community.vectorstores.SupabaseVectorStore
create table if not exists public.documents (
    id bigserial primary key,
    content text,
    metadata jsonb,
    embedding vector(1536)              -- text-embedding-3-small
);

-- Índice IVFFLAT para similitud (cosine)
create index if not exists idx_documents_embedding
    on public.documents using ivfflat (embedding vector_cosine_ops)
    with (lists = 100);

-- Función que usa LangChain para hacer similarity_search
create or replace function public.match_documents(
    query_embedding vector(1536),
    match_count int default 5,
    filter jsonb default '{}'
)
returns table (
    id bigint,
    content text,
    metadata jsonb,
    similarity float
)
language plpgsql
as $$
#variable_conflict use_column
begin
    return query
    select
        id,
        content,
        metadata,
        1 - (documents.embedding <=> query_embedding) as similarity
    from documents
    where metadata @> filter
    order by documents.embedding <=> query_embedding
    limit match_count;
end;
$$;

-- ============================================
-- Tabla 1: chat_history
-- La crea automaticamente PostgresChatMessageHistory.create_tables(),
-- pero la dejamos documentada aqui para referencia.
-- ============================================
-- Estructura generada por langchain-postgres:
--   id BIGSERIAL PK, session_id UUID, message JSONB, created_at TIMESTAMPTZ

-- ============================================
-- Tabla 2: profiles  (extiende auth.users de Supabase)
-- ============================================
create table if not exists public.profiles (
    id uuid primary key references auth.users(id) on delete cascade,
    email text,
    full_name text,
    created_at timestamptz default now()
);

alter table public.profiles enable row level security;

create policy "users can read own profile"
    on public.profiles for select
    using (auth.uid() = id);

create policy "users can update own profile"
    on public.profiles for update
    using (auth.uid() = id);

-- Trigger: al crear usuario en auth.users, crear profile
create or replace function public.handle_new_user()
returns trigger language plpgsql security definer as $$
begin
    insert into public.profiles (id, email)
    values (new.id, new.email);
    return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
    after insert on auth.users
    for each row execute function public.handle_new_user();

-- ============================================
-- Tabla 3: conversations
-- Mapea session_id (UUID) ↔ user_id, con titulo y metadata
-- ============================================
create table if not exists public.conversations (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    title text,
    created_at timestamptz default now(),
    updated_at timestamptz default now()
);

create index if not exists idx_conversations_user_id on public.conversations(user_id);

alter table public.conversations enable row level security;

create policy "users can crud own conversations"
    on public.conversations for all
    using (auth.uid() = user_id);

-- ============================================
-- Tabla 4: documentos_generados
-- Cada vez que el wizard genera un doc, se guarda aca
-- ============================================
create type documento_tipo as enum (
    'reclamo_empresa',
    'denuncia_defensa_consumidor',
    'carta_documento'
);

create table if not exists public.documentos_generados (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    conversation_id uuid references public.conversations(id) on delete set null,
    tipo documento_tipo not null,
    datos_caso jsonb not null,        -- inputs del wizard
    contenido text not null,          -- markdown final renderizado
    articulos_citados jsonb,          -- [{ley:"24240", art:"10"}, ...]
    created_at timestamptz default now()
);

create index if not exists idx_docs_user_id on public.documentos_generados(user_id);

alter table public.documentos_generados enable row level security;

create policy "users can crud own docs"
    on public.documentos_generados for all
    using (auth.uid() = user_id);
