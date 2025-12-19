The assignment requires building a frontend application that allows users to visualize and update an employee organization chart interactively, with support for searching, filtering, and drag-and-drop functionality. The application should consume employee data from a mocked backend API, render both a list view and a hierarchical tree view, and update reporting relationships dynamically based on user interactions.
-The organization hierarchy must be generated using the Manager ID relationship between employees, and any changes made through drag-and-drop interactions should update the manager of the employee and re-render the chart accordingly.

What the Candidate Must Do:

The candidate should:
-Use a frontend library or framework such as React, Vue, Ember, or Angular to build the application.
-Mock backend API endpoints on the client side using tools such as MirageJS, Pretender, or any equivalent alternative.
-Fetch the list of employees from the mocked backend API.
-Model employee data with the following fields:
    -ID
    Name
    Designation
    Team
    Manager (points to another employee’s ID)
-Build a two-column layout consisting of:
    A left sidebar for the employee list and filters.
    A right panel for the organization chart.
-In the left sidebar:
    Display a list of employees pulled from the backend API.
    Show name, designation, and team for each employee in the list.
    Provide a search box to search and jump to an employee using any employee property.
    Provide a dropdown filter to filter employees by a specific team.
    Ensure that when a specific team is selected, the organization chart on the right side shows only employees belonging to that team.
-In the right panel:
    Generate a tree-like organization chart based on the complete list of employees.
    Build the hierarchy strictly using the Manager ID relationship between employees.
-Implement drag-and-drop functionality within the organization chart:

    Allow an employee to be dragged from one position and dropped under another employee.
    Update the dragged employee’s Manager ID based on the new parent.
    Make an API call to update the manager change.
    Re-render the organization chart after the update.
-Use third-party libraries where necessary, but avoid using a single library that provides all functionality out of the box.
-Write custom CSS wherever possible, while using libraries only for specific purposes.
-Ensure that:
    All functionality described in the requirements is fully implemented.
    There are no obvious issues with the visual design or user experience.

-Include a README file in the GitHub repository with installation and execution steps.
-(Optional but encouraged) Include unit or integration test cases (snapshot testing is not required).