# README.md (Updated for NDIS)
# NDIS Support Coordinator Document Generator

An AI-powered document generation system specifically designed for NDIS Support Coordinators. Automates the creation of professional NDIS reports including Change of Circumstance, Progress Reports, Implementation Reports, Support Plans, and Assessments.

## 🏥 Key Features

### **👤 Coordinator Profile Management**
- Provider and coordinator information setup
- Professional contact details management
- Credit balance tracking and management

### **👥 Client Folder System**
- Comprehensive client information storage
- NDIS number and plan period tracking
- Condition and goal management
- Coordinator notes and observations

### **📄 Document Upload & Parsing** 
- Upload OT reports, NDIS plans, medical reports
- AI-powered content extraction and analysis
- Support for PDF, DOCX, and TXT formats
- Automatic document summarization

### **📋 Professional Template Library**
- Change of Circumstance reports
- Implementation reports  
- Progress reports
- Support plans
- Assessment documents

### **🤖 AI-Powered Generation**
- NDIS-compliant professional language
- Evidence-based recommendations
- Person-centered approach
- Formal, objective tone

### **✏️ Advanced Editor & AI Chat**
- Real-time document editing
- AI chat for modifications ("Make this more formal", "Add capacity building focus")
- Version control and change tracking
- Professional PDF/DOCX export

### **💳 Credit System**
- Pay-per-use model (10 credits per generation, 5 per edit)
- Transparent pricing and usage tracking
- Multiple credit package options
- Usage history and billing

## 🚀 Quick Start

### Prerequisites
- Python 3.8+
- OpenAI or Gemini API key (optional for AI features)

### Installation
```bash
# Clone repository
git clone <repository-url>
cd ndis-support-coordinator

# Run setup script
python start_ndis.py
```

The application will:
1. Create virtual environment
2. Install dependencies  
3. Setup NDIS database
4. Create template files
5. Launch Streamlit interface

### Manual Setup
```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Setup database
python scripts/setup_ndis_db.py

# Start application
streamlit run app.py
```

## 📋 User Workflow

### 1. **Initial Setup**
- Complete coordinator profile (provider name, coordinator name, contact info)
- Profile must be complete before accessing other features

### 2. **Client Management** 
- Create client folders with NDIS details
- Add conditions, goals, and coordinator notes
- Upload relevant documents (OT reports, NDIS plans, etc.)

### 3. **Document Generation**
- Select appropriate template for client
- Add specific context for the document
- Upload any supporting documents
- AI generates professional NDIS-compliant content

### 4. **Document Editing**
- Review generated document in editor
- Use AI chat to request modifications
- Track versions and changes
- Export final PDF/DOCX documents

### 5. **Management & History**
- View all generated documents
- Download previous reports
- Manage credit usage and billing
- Track document versions

## 🔧 Technical Architecture

### **Frontend (Streamlit)**
- Multi-page application with role-based navigation
- File upload handling with validation
- Real-time AI chat interface
- Session state management for user data

### **Backend Services**
- `CoordinatorService`: Profile and credits management
- `ClientService`: Client folder and document management  
- `NDISAIService`: AI integration for document generation
- `DocumentService`: PDF/DOCX creation and file processing

### **Database Schema**
```sql
coordinator_profiles (provider info, credits)
    ├── client_folders (NDIS participant data)
    │   ├── client_documents (uploaded files)
    │   └── generated_documents (AI-created reports)
    │       └── document_versions (edit history)
    └── document_templates (NDIS report templates)
```

### **AI Integration**
- OpenAI GPT-4 or Gemini Pro for content generation
- NDIS-specific prompt engineering
- Professional tone and compliance focus
- Document parsing and content extraction

## 💳 Credit System

| Action | Credits | Description |
|--------|---------|-------------|
| Generate Document | 10 | Create new NDIS report |
| AI Edit/Modify | 5 | Request document changes |
| Regenerate | 10 | Start document from scratch |

### Credit Packages
- **Starter**: 50 credits - $25
- **Professional**: 100 credits - $45 (Save $5)
- **Premium**: 250 credits - $100 (Save $25) 
- **Enterprise**: 500 credits - $180 (Save $70)

## 🎯 NDIS Compliance Features

### **Professional Language**
- Person-first terminology
- Objective, evidence-based writing
- Formal assessment language
- NDIS framework alignment

### **Document Structure**
- Standardized NDIS report formats
- Required information sections
- Professional presentation
- Coordinator signature blocks

### **Quality Assurance**
- Template validation
- Content review workflows
- Version control
- Professional formatting

## 🔒 Security & Privacy

### **Data Protection**
- Local SQLite database for client data
- No cloud storage of sensitive information
- Session-based data handling
- Secure file upload validation

### **NDIS Compliance**
- Privacy and confidentiality maintained
- Professional documentation standards
- Audit trail for document changes
- Secure coordinator authentication

## 📈 Performance Metrics

- **Document Generation**: < 45 seconds
- **File Upload**: Up to 50MB documents
- **Concurrent Users**: 50+ coordinators
- **Template Processing**: < 5 seconds
- **AI Response Time**: < 30 seconds

## 🛠️ Development & Customization

### Adding New Templates
1. Create template markdown file in `templates/ndis_reports/`
2. Add template record to database via admin interface
3. Configure field mappings and AI prompts

### Extending AI Capabilities
1. Modify `NDISAIService` prompts for better responses
2. Add new document parsing logic
3. Implement custom editing commands

### Database Migration
```bash
# Export data for production migration
python scripts/export_data.py

# Migrate to PostgreSQL
python scripts/migrate_to_postgres.py
```

## 📞 Support

- **Email**: support@ndis-coordinator.app
- **Documentation**: `/docs` directory
- **API Docs**: `http://localhost:8000/docs` (when backend running)

---

**NDIS Support Coordinator Document Generator** - Streamlining professional