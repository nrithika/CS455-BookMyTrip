import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import {
  Box,
  Button,
  Card,
  CardContent,
  Grid,
  TextField,
  Typography,
  Stack,
  Alert,
  Snackbar,
  Divider,
  Paper,
} from '@mui/material'
import SaveIcon from '@mui/icons-material/Save'
import EditIcon from '@mui/icons-material/Edit'
import BusinessIcon from '@mui/icons-material/Business'
import PhoneIcon from '@mui/icons-material/Phone'
import EmailIcon from '@mui/icons-material/Email'
import LocationOnIcon from '@mui/icons-material/LocationOn'
import LanguageIcon from '@mui/icons-material/Language'
import DescriptionIcon from '@mui/icons-material/Description'
import PageHeader from '../components/PageHeader'

export default function ProviderProfile() {
  const [profile, setProfile] = useState<any>(null)
  const [editing, setEditing] = useState(false)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [snackbar, setSnackbar] = useState<{ open: boolean; message: string; severity?: 'success' | 'error' }>({
    open: false,
    message: '',
  })

  const [formData, setFormData] = useState({
    legal_name: '',
    company_name: '',
    description: '',
    phone: '',
    address: '',
    city: '',
    state: '',
    country: '',
    postal_code: '',
    website: '',
    license_id: '',
    contact_email: '',
  })

  const loadProfile = async () => {
    setLoading(true)
    try {
      const data = await api.getProviderProfile()
      setProfile(data)
      setFormData({
        legal_name: data.legal_name || '',
        company_name: data.company_name || '',
        description: data.description || '',
        phone: data.phone || '',
        address: data.address || '',
        city: data.city || '',
        state: data.state || '',
        country: data.country || '',
        postal_code: data.postal_code || '',
        website: data.website || '',
        license_id: data.license_id || '',
        contact_email: data.contact_email || '',
      })
    } catch (error: any) {
      setSnackbar({ open: true, message: error.message || 'Failed to load profile', severity: 'error' })
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadProfile()
  }, [])

  const handleSave = async () => {
    setSaving(true)
    try {
      const updated = await api.updateProviderProfile(formData)
      setProfile(updated)
      setEditing(false)
      setSnackbar({ open: true, message: 'Profile updated successfully!', severity: 'success' })
    } catch (error: any) {
      setSnackbar({ open: true, message: error.message || 'Failed to update profile', severity: 'error' })
    } finally {
      setSaving(false)
    }
  }

  const handleCancel = () => {
    if (profile) {
      setFormData({
        legal_name: profile.legal_name || '',
        company_name: profile.company_name || '',
        description: profile.description || '',
        phone: profile.phone || '',
        address: profile.address || '',
        city: profile.city || '',
        state: profile.state || '',
        country: profile.country || '',
        postal_code: profile.postal_code || '',
        website: profile.website || '',
        license_id: profile.license_id || '',
        contact_email: profile.contact_email || '',
      })
    }
    setEditing(false)
  }

  if (loading) {
    return (
      <Box>
        <PageHeader title="Provider Profile" subtitle="Manage your business information" />
        <Card sx={{ mt: 2 }}>
          <CardContent>
            <Typography>Loading...</Typography>
          </CardContent>
        </Card>
      </Box>
    )
  }

  return (
    <Box>
      <PageHeader
        title="Provider Profile"
        subtitle="Manage your business information and contact details"
        actions={
          <Stack direction="row" spacing={1}>
            {!editing ? (
              <Button variant="contained" startIcon={<EditIcon />} onClick={() => setEditing(true)}>
                Edit Profile
              </Button>
            ) : (
              <>
                <Button variant="outlined" onClick={handleCancel} disabled={saving}>
                  Cancel
                </Button>
                <Button variant="contained" startIcon={<SaveIcon />} onClick={handleSave} disabled={saving}>
                  {saving ? 'Saving...' : 'Save Changes'}
                </Button>
              </>
            )}
          </Stack>
        }
      />

      <Grid container spacing={3} sx={{ mt: 1 }}>
        {/* Profile Overview */}
        <Grid item xs={12} md={4}>
          <Card sx={{ borderRadius: 3 }}>
            <CardContent>
              <Stack spacing={2}>
                <Box sx={{ textAlign: 'center', pb: 2, borderBottom: '1px solid', borderColor: 'divider' }}>
                  <BusinessIcon sx={{ fontSize: 64, color: 'primary.main', mb: 1 }} />
                  <Typography variant="h5" sx={{ fontWeight: 700 }}>
                    {profile?.company_name || profile?.legal_name || 'Your Company'}
                  </Typography>
                  {profile?.email && (
                    <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5 }}>
                      {profile.email}
                    </Typography>
                  )}
                </Box>

                {profile?.description && (
                  <Box>
                    <Typography variant="subtitle2" color="text.secondary" gutterBottom>
                      <DescriptionIcon sx={{ fontSize: 16, verticalAlign: 'middle', mr: 0.5 }} />
                      About
                    </Typography>
                    <Typography variant="body2">{profile.description}</Typography>
                  </Box>
                )}

                {profile?.phone && (
                  <Box>
                    <Typography variant="subtitle2" color="text.secondary" gutterBottom>
                      <PhoneIcon sx={{ fontSize: 16, verticalAlign: 'middle', mr: 0.5 }} />
                      Phone
                    </Typography>
                    <Typography variant="body2">{profile.phone}</Typography>
                  </Box>
                )}

                {profile?.contact_email && (
                  <Box>
                    <Typography variant="subtitle2" color="text.secondary" gutterBottom>
                      <EmailIcon sx={{ fontSize: 16, verticalAlign: 'middle', mr: 0.5 }} />
                      Contact Email
                    </Typography>
                    <Typography variant="body2">{profile.contact_email}</Typography>
                  </Box>
                )}

                {(profile?.address || profile?.city || profile?.state || profile?.country) && (
                  <Box>
                    <Typography variant="subtitle2" color="text.secondary" gutterBottom>
                      <LocationOnIcon sx={{ fontSize: 16, verticalAlign: 'middle', mr: 0.5 }} />
                      Address
                    </Typography>
                    <Typography variant="body2">
                      {[profile.address, profile.city, profile.state, profile.country, profile.postal_code]
                        .filter(Boolean)
                        .join(', ')}
                    </Typography>
                  </Box>
                )}

                {profile?.website && (
                  <Box>
                    <Typography variant="subtitle2" color="text.secondary" gutterBottom>
                      <LanguageIcon sx={{ fontSize: 16, verticalAlign: 'middle', mr: 0.5 }} />
                      Website
                    </Typography>
                    <Typography variant="body2">
                      <a href={profile.website} target="_blank" rel="noopener noreferrer" style={{ color: 'inherit' }}>
                        {profile.website}
                      </a>
                    </Typography>
                  </Box>
                )}

                {profile?.license_id && (
                  <Box>
                    <Typography variant="subtitle2" color="text.secondary" gutterBottom>
                      License ID
                    </Typography>
                    <Typography variant="body2">{profile.license_id}</Typography>
                  </Box>
                )}
              </Stack>
            </CardContent>
          </Card>
        </Grid>

        {/* Edit Form */}
        <Grid item xs={12} md={8}>
          <Card sx={{ borderRadius: 3 }}>
            <CardContent>
              <Typography variant="h6" gutterBottom>
                {editing ? 'Edit Profile Information' : 'Profile Information'}
              </Typography>
              <Divider sx={{ mb: 3 }} />

              <Grid container spacing={2}>
                <Grid item xs={12} sm={6}>
                  <TextField
                    fullWidth
                    label="Legal Name"
                    value={formData.legal_name}
                    onChange={(e) => setFormData({ ...formData, legal_name: e.target.value })}
                    disabled={!editing}
                    helperText="Official legal name of your business"
                  />
                </Grid>
                <Grid item xs={12} sm={6}>
                  <TextField
                    fullWidth
                    label="Company Name"
                    value={formData.company_name}
                    onChange={(e) => setFormData({ ...formData, company_name: e.target.value })}
                    disabled={!editing}
                    helperText="Display name for your company"
                  />
                </Grid>

                <Grid item xs={12}>
                  <TextField
                    fullWidth
                    multiline
                    rows={4}
                    label="Description"
                    value={formData.description}
                    onChange={(e) => setFormData({ ...formData, description: e.target.value })}
                    disabled={!editing}
                    helperText="Brief description of your services"
                  />
                </Grid>

                <Grid item xs={12} sm={6}>
                  <TextField
                    fullWidth
                    label="Phone"
                    value={formData.phone}
                    onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
                    disabled={!editing}
                    type="tel"
                  />
                </Grid>
                <Grid item xs={12} sm={6}>
                  <TextField
                    fullWidth
                    label="Contact Email"
                    value={formData.contact_email}
                    onChange={(e) => setFormData({ ...formData, contact_email: e.target.value })}
                    disabled={!editing}
                    type="email"
                    helperText="Public contact email for customers"
                  />
                </Grid>

                <Grid item xs={12}>
                  <TextField
                    fullWidth
                    label="Address"
                    value={formData.address}
                    onChange={(e) => setFormData({ ...formData, address: e.target.value })}
                    disabled={!editing}
                    multiline
                    rows={2}
                  />
                </Grid>

                <Grid item xs={12} sm={4}>
                  <TextField
                    fullWidth
                    label="City"
                    value={formData.city}
                    onChange={(e) => setFormData({ ...formData, city: e.target.value })}
                    disabled={!editing}
                  />
                </Grid>
                <Grid item xs={12} sm={4}>
                  <TextField
                    fullWidth
                    label="State"
                    value={formData.state}
                    onChange={(e) => setFormData({ ...formData, state: e.target.value })}
                    disabled={!editing}
                  />
                </Grid>
                <Grid item xs={12} sm={4}>
                  <TextField
                    fullWidth
                    label="Country"
                    value={formData.country}
                    onChange={(e) => setFormData({ ...formData, country: e.target.value })}
                    disabled={!editing}
                  />
                </Grid>

                <Grid item xs={12} sm={6}>
                  <TextField
                    fullWidth
                    label="Postal Code"
                    value={formData.postal_code}
                    onChange={(e) => setFormData({ ...formData, postal_code: e.target.value })}
                    disabled={!editing}
                  />
                </Grid>
                <Grid item xs={12} sm={6}>
                  <TextField
                    fullWidth
                    label="Website"
                    value={formData.website}
                    onChange={(e) => setFormData({ ...formData, website: e.target.value })}
                    disabled={!editing}
                    type="url"
                    helperText="Your company website URL"
                  />
                </Grid>

                <Grid item xs={12}>
                  <TextField
                    fullWidth
                    label="License ID"
                    value={formData.license_id}
                    onChange={(e) => setFormData({ ...formData, license_id: e.target.value })}
                    disabled={!editing}
                    helperText="Business license or registration number"
                  />
                </Grid>
              </Grid>

              {editing && (
                <Stack direction="row" spacing={2} sx={{ mt: 3 }}>
                  <Button variant="contained" startIcon={<SaveIcon />} onClick={handleSave} disabled={saving}>
                    {saving ? 'Saving...' : 'Save Changes'}
                  </Button>
                  <Button variant="outlined" onClick={handleCancel} disabled={saving}>
                    Cancel
                  </Button>
                </Stack>
              )}
            </CardContent>
          </Card>
        </Grid>
      </Grid>

      <Snackbar
        open={snackbar.open}
        autoHideDuration={6000}
        onClose={() => setSnackbar({ ...snackbar, open: false })}
      >
        <Alert severity={snackbar.severity || 'info'} onClose={() => setSnackbar({ ...snackbar, open: false })}>
          {snackbar.message}
        </Alert>
      </Snackbar>
    </Box>
  )
}

