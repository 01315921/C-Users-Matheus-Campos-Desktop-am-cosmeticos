# A&M Cosméticos — Loja Virtual & Sistema de Gestão Completo

Sistema completo de e-commerce no varejo para **A&M Cosméticos** (body splashes, perfumes acessíveis de alta fixação, hidratantes e kits presenteáveis), desenvolvido com visual delicado, checkout integrado ao **Mercado Pago**, cálculo automático de CEP/frete e **Painel Administrativo** completo.

---

## Como iniciar no seu computador

1. Dê dois cliques em **`INICIAR_LOJA.bat`** (ou execute `python app.py` no terminal dentro desta pasta).
2. Acesse no navegador:
   - **Loja Virtual:** `http://127.0.0.1:5000`
   - **Painel Administrativo:** `http://127.0.0.1:5000/admin`

### Login Inicial do Painel Administrativo
- **E-mail:** `admin@amcosmeticos.com.br`
- **Senha:** `amcosmeticos2026`
*(Altere sua senha em **Loja & Mercado Pago → Alterar Senha do Painel** antes de publicar na internet.)*

---

## O que já está pronto e integrado

### Loja Virtual (`/`)
- Visual delicado em tons de porcelana, rosé e champagne (totalmente responsivo para celular).
- **12 produtos iniciais cadastrados** com pirâmide olfativa (Topo, Coração e Fundo), intensidade, duração e referências de perfil.
- **Filtros inteligentes** por categoria, família olfativa, preço, ordenação e busca em tempo real (inclusive por notas como "baunilha" ou "cerejeira").
- **Quiz "Descubra sua Fragrância Ideal"** com recomendação inteligente do catálogo real.
- **Sacola inteligente** com barra de progresso de Frete Grátis, sugestão de complemento e cupons (`BEMVINDO10`, `AM15`, `MIMOS20`).
- **Checkout em 3 passos** com busca automática de endereço via **ViaCEP**, cálculo de frete (PAC, SEDEX, Motoboy Local e Frete Grátis), **Pix com 5% OFF automático** e **Cartão de Crédito (Mercado Pago)**.
- **Rastreamento de Pedido** para clientes consultarem status e código dos Correios.
- **Clube VIP (Newsletter)** e avaliações reais salvas no banco de dados SQLite (`data/am_cosmeticos.db`).

### Painel Administrativo (`/admin`)
- **Dashboard Executivo:** faturamento, pedidos, ticket médio, gráfico por categoria e alertas de estoque baixo.
- **Produtos & Estoque:** cadastro/edição/exclusão, cálculo automático de margem de lucro, pirâmide olfativa e **upload de fotos reais** dos seus frascos.
- **Pedidos & Entregas:** atualização de pagamento, status de envio, código de rastreio e aviso direto no WhatsApp do cliente.
- **Cupons, Avaliações e Exportação de Contatos VIP (CSV)** para Excel/WhatsApp.
- **Configurações da Empresa & Mercado Pago:** configure WhatsApp, frete grátis, desconto Pix e credenciais do Mercado Pago direto pela tela.

---

## Como ativar pagamentos reais (Mercado Pago)
1. Acesse [Mercado Pago Developers](https://www.mercadopago.com.br/developers) com a conta da empresa e crie uma aplicação de **Checkout Transparente / Checkout Pro**.
2. Copie o **Access Token** e a **Public Key**.
3. Entre no **Painel Admin (`/admin`) → Loja & Mercado Pago**, cole as chaves e troque o modo de `Demonstração` para **Produção (Real)**.
4. Quando o site estiver online em HTTPS (ex.: Render), configure no Mercado Pago a URL de Webhook: `https://seu-dominio.com.br/api/webhooks/mercadopago` para aprovação automática de Pix e Cartão.

## Como colocar na internet (Render)
Este projeto já inclui `requirements.txt` e `render.yaml` prontos para publicar no **Render** conectando seu repositório GitHub.
