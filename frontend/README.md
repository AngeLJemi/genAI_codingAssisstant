# AI Code Review Assistant - Frontend

This is the web frontend for the AI Code Review Assistant system. It provides a modern, responsive interface for interacting with the multi-agent AI code review system.

## Features

- **Repository Submission**: Submit GitHub repositories for comprehensive AI analysis
- **PR Monitoring**: Set up automated monitoring for pull requests
- **Manual Reviews**: Request specific types of code reviews
- **Repository Management**: View all analyzed repositories and their status
- **Real-time Notifications**: Toast notifications for all operations
- **Responsive Design**: Works on desktop, tablet, and mobile devices

## Technology Stack

- **HTML5**: Semantic markup with modern accessibility features
- **CSS3**: Modern responsive design with CSS Grid and Flexbox
- **Vanilla JavaScript**: No frameworks - pure ES6+ JavaScript
- **Font Awesome**: Icons for better user experience
- **RESTful API**: Integrates with FastAPI backend

## File Structure

```
frontend/
├── index.html          # Main HTML file with all UI components
├── styles.css          # Comprehensive CSS with responsive design
├── app.js             # JavaScript application logic and API integration
└── README.md          # This file
```

## Getting Started

### Prerequisites

1. FastAPI backend server running on port 8000
2. Modern web browser with JavaScript enabled

### Running the Frontend

The frontend is served automatically by the FastAPI backend. Simply:

1. Start the FastAPI server:
   ```bash
   cd iNextlabs_CapstoneProject
   python -m uvicorn src.api.main:app --reload --host 0.0.0.0 --port 8000
   ```

2. Open your browser and navigate to:
   ```
   http://localhost:8000
   ```

The frontend will be served directly from the FastAPI application.

## Usage Guide

### 1. Submit Repository for Analysis

1. Navigate to the "Submit Repository" tab (default)
2. Enter a valid GitHub repository URL
3. Provide your email address for notifications
4. Select the analysis type and options
5. Click "Start Analysis"
6. You'll receive an email when the analysis is complete

### 2. Set Up PR Monitoring

1. Go to the "PR Monitor" tab
2. Enter the repository URL to monitor
3. Provide your notification email
4. Set the check interval (default: 5 minutes)
5. Click "Start Monitoring"
6. The system will automatically review new PRs

### 3. Request Manual Review

1. Switch to the "Manual Review" tab
2. Enter the repository URL
3. Select the type of review you want
4. Optionally specify focus areas or files
5. Click "Start Manual Review"
6. Receive detailed analysis via email

### 4. View Repository History

1. Click on the "Repositories" tab
2. Browse all previously analyzed repositories
3. Use the search bar to find specific repositories
4. Click on any repository for more details (coming soon)

## API Integration

The frontend communicates with the FastAPI backend using these endpoints:

- `POST /api/submit-repository` - Submit repository for analysis
- `POST /api/monitor-repository` - Set up PR monitoring
- `POST /api/manual-review` - Request manual review
- `GET /api/repositories` - List all repositories
- `GET /api/health` - Check system health

## Customization

### Changing API URL

If your FastAPI server runs on a different host/port, update the `API_BASE_URL` in `app.js`:

```javascript
const API_BASE_URL = 'http://your-server:port/api';
```

### Styling

The CSS uses CSS custom properties (variables) for easy theming. Key variables are defined in `:root`:

```css
:root {
    --primary-color: #2563eb;
    --success-color: #10b981;
    --error-color: #ef4444;
    /* ... more variables */
}
```

### Adding Features

The JavaScript code is modular and easy to extend:

1. Add new form handlers in the `setupEventListeners()` function
2. Create new API functions following the `makeApiRequest()` pattern
3. Add new UI components by extending the HTML and CSS

## Browser Support

- Chrome/Chromium 60+
- Firefox 55+
- Safari 12+
- Edge 79+

## Troubleshooting

### Cannot Connect to API

1. Ensure the FastAPI server is running
2. Check that the server is accessible at `http://localhost:8000`
3. Verify CORS settings allow your domain
4. Check browser console for specific error messages

### Forms Not Submitting

1. Check that all required fields are filled
2. Verify email addresses are in valid format
3. Ensure GitHub URLs are properly formatted
4. Check browser console for JavaScript errors

### Responsive Issues

1. The design is mobile-first and responsive
2. If layout issues occur, check CSS viewport meta tag
3. Test in different browsers and screen sizes
4. Report specific device/browser combinations with issues

## Contributing

To contribute to the frontend:

1. Follow existing code style and patterns
2. Test on multiple browsers and devices
3. Ensure accessibility standards are maintained
4. Add comments for complex functionality

## License

This frontend is part of the AI Code Review Assistant project. See the main project README for license information.