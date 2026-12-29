
  window.dataLayer = window.dataLayer || [];
  function gtag() { window.dataLayer.push(arguments); }

  gtag('consent', 'default', {
    analytics_storage: 'denied',
    ad_storage: 'denied',
    ad_user_data: 'denied',
    ad_personalization: 'denied',
    region: [
        'AT', 'BE', 'BG', 'HR', 'CY', 'CZ', 'DK', 'EE', 'FI', 'FR', 'DE', 'GR', 'HU', 'IE', 'IT', 'LV', 'LT', 'LU', 'MT', 'NL', 'PL', 'PT', 'RO', 'SK', 'SI', 'ES', 'SE', 'IS', 'LI', 'NO', 'GB', 'CH'
      ]
  });

  gtag('consent', 'default', {
    analytics_storage: 'granted',
    ad_storage: 'denied',
    ad_user_data: 'denied',
    ad_personalization: 'denied'
  });

  gtag('js', new Date());
  const entryCampaign = window.PortfolioEntry?.campaign;
  gtag('config', 'G-79SCJTBGQ1', {
    allow_google_signals: false,
    allow_ad_personalization_signals: false,
    ...(entryCampaign ? {
      campaign_source: entryCampaign.source,
      campaign_medium: entryCampaign.medium,
      campaign_name: entryCampaign.campaign
    } : {})
  });
