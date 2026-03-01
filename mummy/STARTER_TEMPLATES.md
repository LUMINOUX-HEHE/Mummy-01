# MUMMY Pre-Approved Starter Templates

## Overview

Pre-Approved Starter Templates allow MUMMY to start from a known-good project structure instead of generating everything from scratch. This provides several benefits:

- **Faster Project Setup**: Skip the initial scaffolding phase
- **Best Practices Built-in**: Templates include production-ready configurations
- **Consistent Structure**: All projects follow the same organizational patterns
- **Reduced AI Token Usage**: Less code generation needed
- **Higher Quality Output**: Start with tested, validated code

## Quick Start

### Using a Template

```bash
# List available templates
mummy create --list-templates

# Create a project with a template
mummy create my-app -p "Build a React dashboard" -t react-typescript-starter

# Create a vanilla HTML/CSS/JS project
mummy create my-site -p "Build a landing page" -t vanilla-starter
```

### Template Commands

```bash
# List all templates
mummy template list

# Get detailed info about a template
mummy template info react-typescript-starter

# Create a template from an existing project
mummy template create ./my-existing-project my-custom-template

# Delete a user template
mummy template delete my-custom-template
```

## Available Templates

### 1. vanilla-starter

A clean vanilla HTML/CSS/JavaScript starter template with modern best practices.

**Structure:**
```
├── index.html          # Main HTML file
├── css/
│   └── styles.css      # CSS with variables and responsive design
├── js/
│   └── main.js         # ES6 JavaScript with utilities
├── assets/             # Static assets
└── .env.example        # Environment variables template
```

**Features:**
- Modern HTML5 semantic markup
- CSS variables for theming
- Dark mode support
- Responsive design
- ES6 JavaScript
- Accessibility-ready
- Form handling with validation

**Use When:**
- Building simple landing pages
- Creating static websites
- Learning web development
- Need maximum browser compatibility

### 2. react-typescript-starter

A modern React + TypeScript starter template with Vite, ESLint, and Prettier configured.

**Structure:**
```
├── src/
│   ├── main.tsx        # Entry point
│   ├── App.tsx         # Main App component
│   ├── components/     # Reusable components
│   │   ├── Header.tsx
│   │   └── Footer.tsx
│   ├── pages/          # Page components
│   │   ├── Home.tsx
│   │   ├── About.tsx
│   │   └── Contact.tsx
│   ├── lib/            # Utility functions
│   │   └── utils.ts
│   └── styles/         # Global styles
│       └── globals.css
├── public/             # Static assets
├── package.json
├── tsconfig.json
├── vite.config.ts
├── eslint.config.js
├── prettier.config.js
└── .env.example
```

**Features:**
- React 18 with hooks
- TypeScript for type safety
- Vite for fast development
- React Router for navigation
- ESLint + Prettier configured
- CSS variables for theming
- Path aliases (@/, @components/, etc.)
- Dark mode support

**Use When:**
- Building SPAs (Single Page Applications)
- Need type safety
- Want fast development experience
- Building complex UIs

### 3. nextjs-starter

A modern Next.js 14+ starter template with App Router, TypeScript, and Tailwind CSS.

**Structure:**
```
├── app/
│   ├── layout.tsx       # Root layout with metadata
│   ├── page.tsx         # Home page
│   ├── globals.css      # Global styles with Tailwind
│   ├── about/
│   │   └── page.tsx     # About page
│   └── contact/
│       └── page.tsx     # Contact page with form
├── components/
│   ├── Header.tsx       # Navigation header
│   └── Footer.tsx       # Footer component
├── lib/
│   └── utils.ts         # Utility functions
├── public/              # Static assets
├── package.json
├── tsconfig.json
├── next.config.js
├── tailwind.config.ts
├── postcss.config.js
├── .eslintrc.json
└── .env.example
```

**Features:**
- Next.js 14 with App Router
- React 18 with Server Components
- TypeScript for type safety
- Tailwind CSS for styling
- Dark mode support
- SEO-optimized with metadata API
- Responsive design
- Client and Server Components

**Use When:**
- Building production web applications
- Need SEO optimization
- Want server-side rendering
- Building full-stack applications
- Need API routes

## Template Variables

Templates support variable substitution using `{{VARIABLE_NAME}}` syntax:

| Variable | Description | Example |
|----------|-------------|---------|
| `{{PROJECT_NAME}}` | Project name | "my-awesome-app" |
| `{{PROJECT_DESCRIPTION}}` | Project description | "A React dashboard" |
| `{{YEAR}}` | Current year | "2026" |

These are automatically replaced when a template is applied.

## Creating Custom Templates

### From an Existing Project

```bash
# Create a template from any project directory
mummy template create ./my-project my-custom-template -d "My custom template"
```

### Template Structure

A valid template must have:

1. **`template.json`** - Template metadata file
2. **Project files** - Any files to include in the template

**template.json example:**
```json
{
  "name": "my-custom-template",
  "template_type": "react-typescript",
  "version": "1.0.0",
  "description": "My custom React template with specific configurations",
  "author": "Your Name",
  "tags": ["react", "typescript", "custom"],
  "tech_stack": {
    "frontend_framework": "react",
    "css_framework": "tailwind",
    "use_typescript": true,
    "has_backend": false,
    "has_database": false
  },
  "features": [
    "react-18",
    "typescript",
    "tailwind-css"
  ]
}
```

### Template Types

| Type | Description |
|------|-------------|
| `vanilla` | Plain HTML/CSS/JS |
| `react-typescript` | React with TypeScript |
| `react-javascript` | React with JavaScript |
| `nextjs-typescript` | Next.js with TypeScript |
| `nextjs-javascript` | Next.js with JavaScript |
| `vue-typescript` | Vue.js with TypeScript |
| `vue-javascript` | Vue.js with JavaScript |
| `angular` | Angular framework |
| `fullstack-node` | Full stack with Node.js backend |
| `custom` | Custom template type |

## Template Locations

Templates are stored in three locations:

1. **Built-in Templates**: `mummy/core/templates/`
2. **User Templates**: `~/.mummy_templates/`
3. **Custom Location**: Specify via `TemplateManager(custom_templates_dir=...)`

## How Templates Work with MUMMY Workflow

When you use a template:

1. **Template Application**: Files are copied to the project directory
2. **Variable Substitution**: Template variables are replaced
3. **Tech Stack Detection**: MUMMY uses the template's tech stack
4. **Workflow Continues**: MUMMY enhances the template based on your prompt

This means you get:
- Pre-configured project structure
- All dependencies and configurations
- MUMMY's intelligent code generation on top

## Best Practices

### 1. Choose the Right Template

- **Landing Pages**: Use `vanilla-starter`
- **SPAs**: Use `react-typescript-starter`
- **Complex Apps**: Create a custom template with your preferred stack

### 2. Customize After Creation

Templates provide a starting point. MUMMY will:
- Add components based on your prompt
- Generate additional pages
- Create API integrations
- Add tests

### 3. Create Team Templates

For team consistency:
1. Create a template from your best project
2. Share the template directory
3. All team members use the same starting point

### 4. Version Control Templates

Store custom templates in version control:
```bash
# Create a templates repository
git init my-mummy-templates

# Add your templates
cp -r ~/.mummy_templates/* my-mummy-templates/

# Push to shared repository
git remote add origin <repo-url>
git push -u origin main
```

## Troubleshooting

### Template Not Found

```bash
# Check available templates
mummy template list

# Verify template name (case-sensitive)
mummy template info <template-name>
```

### Template Application Failed

Common causes:
- Target directory not empty
- Insufficient permissions
- Invalid template structure

### Variable Substitution Issues

Variables use double braces: `{{VARIABLE_NAME}}`
- Ensure correct syntax
- Check for typos in variable names
- Variables are case-sensitive

## Future Enhancements

Planned features for templates:

1. **Template Inheritance**: Extend existing templates
2. **Template Composition**: Combine multiple templates
3. **Interactive Prompts**: Templates can ask for user input
4. **Post-Install Scripts**: Run commands after template application
5. **Template Registry**: Share templates with the community

## API Reference

### TemplateManager

```python
from mummy.core.template_manager import TemplateManager, TemplateType

# Initialize
manager = TemplateManager()

# List templates
templates = manager.list_templates()

# Get template info
metadata = manager.get_template("react-typescript-starter")

# Apply template
result = manager.apply_template(
    "react-typescript-starter",
    Path("./my-project"),
    variables={"PROJECT_NAME": "my-project"}
)

# Create template from project
metadata = manager.create_template_from_project(
    Path("./my-project"),
    "my-template",
    TemplateType.REACT_TYPESCRIPT,
    "My custom template"
)

# Delete template
manager.delete_template("my-template")
```

## Contributing Templates

To contribute a template to MUMMY:

1. Create a well-structured template
2. Add comprehensive `template.json`
3. Test with various prompts
4. Submit a pull request to `mummy/core/templates/`

---

**Happy coding with MUMMY!** 🚀
