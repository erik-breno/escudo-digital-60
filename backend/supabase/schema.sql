-- =====================================================================
-- Escudo Digital 60+ — banco de dados no Supabase (PostgreSQL)
--
-- Como usar: no painel do Supabase, abra "SQL Editor", cole TODO este
-- arquivo e clique em "Run". Pode rodar de novo sem perder dados.
--
-- Segurança: todas as tabelas têm RLS (Row Level Security) ligada e
-- NENHUMA regra de acesso público. Ou seja: só o servidor do Escudo
-- (com a chave secreta) consegue ler e gravar. A chave pública do
-- Supabase ("anon"/"publishable") não acessa nada.
--
-- Nenhuma tabela guarda nome, CPF, telefone, IP ou mensagem.
-- =====================================================================

-- ---------------------------------------------------------------------
-- 1. Contagem anônima de uso (por dia)
-- ---------------------------------------------------------------------
create table if not exists public.uso_diario (
  dia    date    not null,
  chave  text    not null check (length(chave) <= 60),
  total  integer not null default 0 check (total >= 0),
  primary key (dia, chave)
);

-- Soma várias contagens de uma vez (o servidor manda a cada 30 segundos)
create or replace function public.registrar_uso(itens jsonb)
returns void
language sql
set search_path = public
as $$
  insert into public.uso_diario (dia, chave, total)
  select (i->>'dia')::date, i->>'chave', (i->>'qtd')::integer
  from jsonb_array_elements(itens) as i
  on conflict (dia, chave)
  do update set total = public.uso_diario.total + excluded.total;
$$;

-- ---------------------------------------------------------------------
-- 2. Oficinas (a equipe cadastra um código para cada oficina)
--    Exemplo: insert into public.oficinas (codigo, descricao)
--             values ('CRAS-NOVA-2027', 'CRAS Nova República, 12/08/2027');
-- ---------------------------------------------------------------------
create table if not exists public.oficinas (
  codigo     text primary key check (codigo ~ '^[A-Z0-9][A-Z0-9-]{2,19}$'),
  descricao  text,
  ativa      boolean not null default true,
  criada_em  timestamptz not null default now()
);

-- ---------------------------------------------------------------------
-- 3. Respostas do teste (antes = 'pre', depois = 'pos')
--    Vale a PRIMEIRA resposta de cada pessoa em cada item e fase.
-- ---------------------------------------------------------------------
create table if not exists public.oficina_respostas (
  id            bigint generated always as identity primary key,
  criado_em     timestamptz not null default now(),
  oficina       text     not null references public.oficinas (codigo) on update cascade,
  participante  smallint not null check (participante between 1 and 999),
  fase          text     not null check (fase in ('pre', 'pos')),
  item          text     not null check (length(item) <= 40),
  resposta      text     not null,
  acertou       boolean  not null,
  unique (oficina, participante, fase, item)
);

-- 'link' = a pessoa tocou no link falso da mensagem (conta como erro).
-- A regra fica separada para valer também em bancos criados antes dela.
alter table public.oficina_respostas drop constraint if exists oficina_respostas_resposta_check;
alter table public.oficina_respostas add constraint oficina_respostas_resposta_check
  check (resposta in ('golpe', 'seguro', 'nao_sei', 'link'));

-- ---------------------------------------------------------------------
-- 4. Questionário SUS (10 notas de 1 a 5; pontuação de 0 a 100)
-- ---------------------------------------------------------------------
create table if not exists public.oficina_sus (
  id            bigint generated always as identity primary key,
  criado_em     timestamptz not null default now(),
  oficina       text       not null references public.oficinas (codigo) on update cascade,
  participante  smallint   not null check (participante between 1 and 999),
  respostas     smallint[] not null check (
                  array_length(respostas, 1) = 10
                  and 1 <= all (respostas) and 5 >= all (respostas)
                ),
  pontuacao     numeric(5, 1) not null check (pontuacao between 0 and 100),
  unique (oficina, participante)
);

-- ---------------------------------------------------------------------
-- 5. Segurança: só o servidor (chave secreta) acessa
-- ---------------------------------------------------------------------
alter table public.uso_diario        enable row level security;
alter table public.oficinas          enable row level security;
alter table public.oficina_respostas enable row level security;
alter table public.oficina_sus       enable row level security;

revoke all on function public.registrar_uso(jsonb) from public, anon, authenticated;
grant execute on function public.registrar_uso(jsonb) to service_role;
