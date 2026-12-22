-- Refresh only on INSERT. Each holding edit appends an owner-scoped transaction.
ALTER PUBLICATION supabase_realtime ADD TABLE public.portfolios, public.portfolio_transactions,
  public.risk_profiles, public.prediction_logs;

-- Bucket configuration is managed in config.toml. Limit paths to each JWT subject.
CREATE POLICY folio_private_read ON storage.objects FOR SELECT TO authenticated
USING (bucket_id IN ('portfolio-documents', 'investor-avatars') AND (storage.foldername(name))[1] = (select auth.uid())::text);
CREATE POLICY folio_private_insert ON storage.objects FOR INSERT TO authenticated
WITH CHECK (bucket_id IN ('portfolio-documents', 'investor-avatars') AND (storage.foldername(name))[1] = (select auth.uid())::text);
CREATE POLICY folio_private_delete ON storage.objects FOR DELETE TO authenticated
USING (bucket_id IN ('portfolio-documents', 'investor-avatars') AND (storage.foldername(name))[1] = (select auth.uid())::text);
