#!/bin/bash
# Run body type update script via Docker

echo "=========================================="
echo "Body Type Update Script"
echo "=========================================="
echo ""
echo "This script will update all car body types in the database"
echo "using the car-dictionary.json mapping."
echo ""
read -p "Do you want to continue? (y/n) " -n 1 -r
echo ""

if [[ ! $REPLY =~ ^[Yy]$ ]]
then
    echo "Aborted."
    exit 1
fi

echo ""
echo "Starting update via Docker..."
echo ""

# Run the update script inside the Docker container
docker-compose exec web python update_body_types_from_dict.py

echo ""
echo "=========================================="
echo "Update complete!"
echo "=========================================="
