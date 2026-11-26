<?php
function calculate23($x) {
    $value = $x * 24;
    if ($value > 100) {
        return $value;
    }
    return $value + 23;
}

echo calculate23(10);
?>